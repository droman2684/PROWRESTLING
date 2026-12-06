# 3D Animation and Combat Implementation Handoff

## Purpose and working rules

This document turns the independent review of `audit_package/` into an implementation plan for the live project. The goal is reliable, responsive classic wrestling combat with readable paired animation and distinct legend identities. Implement and verify against the actual game, not only the standalone labs.

The audit package contains snapshots; edit the corresponding files under `src/` and the project's tests. Before editing, compare snapshot and live files: the workspace contains ongoing, uncommitted work. Preserve existing changes and resolve differences deliberately. Read `KNOWN_ISSUES.md`, the existing architecture documents, and project instructions. Existing behavior and controls take precedence over proposed bindings below until verified.

The review was based on source, test snapshots, metrics, and still contact sheets. It did not include a fresh test run or hands-on play. Visual observations and balance concerns are hypotheses to validate, not established regressions. Do not claim a feature is complete based solely on lab tests or finite-matrix checks.

## Completion criteria

1. A match and the striking lab use the same authoritative rules for strike timing, contact, damage, hit reactions, guard breaks, buffering, and whiff recovery, or any intentional differences are documented and independently tested.
2. Final rendered paired poses preserve grips and floor contact across transitions, both directions of a large height mismatch, and the full move duration. Maximum errors and their timing are recorded, not just averages.
3. Move selection, cancels, reversals, submissions, and pin outcomes are tested in actual match simulation. Manual play and broadcast-camera footage confirm readability and responsiveness.
4. Each live legend has recognizable, documented gameplay and presentation differences without requiring a unique animation for every move.
5. Tests and evidence are reproducible from a stated project revision, environment, assets, and commands. Known exceptions have explicit reasons and thresholds.

## Phase 0: establish a baseline

### 0.1 Inventory and preserve the current state

- Inspect `git status`, project instructions, and the live versions of `src/prototype.py`, `src/render3d/strike_combat.py`, `strike_library.py`, `strikes.py`, `grapple_library.py`, `sim_bridge.py`, `live_rig.py`, `footwork.py`, `choreo.py`, and relevant tests.
- Diff each audit snapshot against its live equivalent. Record the commit, uncommitted changes, Python version, dependencies, rig asset hashes, and exact test commands in a short verification log. Do not reset or overwrite unrelated work.
- Identify the match simulation tick rate, render update rate, coordinate conventions, authoritative state and collision functions, input dispatch, pin/submission state transitions, and current player-facing bindings. Trace both human and CPU paths.
- Run existing striking and grappling gates from the live project. Record failures before making changes. Capture representative real-match video or frame sequences at default broadcast zoom: strike hit, block, miss, counter, run-to-strike, lock-up, slam, submission, pin, and getup.

### 0.2 Make evidence reproducible

The package tests import live `src/render3d` and assets, so the bundle is not independently executable as currently described in `audit_package/README.md`. Either package the needed sources, dependencies, and assets, or change the documentation to identify the required project revision and setup. Include a script or manifest comparing snapshot and live file hashes. Replace unsupported quality scores with measurements, thresholds, and links to included evidence. Do not reproduce external absolute `file:///` links as portable evidence.

**Verify:** A clean checkout with the documented assets can run the specified commands; a modified source snapshot or missing asset produces a clear diagnostic. Record any external asset licensing constraints separately if applicable.

## Phase 1: make match combat authoritative

### 1.1 Choose one strike state and collision model

**Evidence:** `src/render3d/strike_combat.py` defines `StrikeStateMachine` and `evaluate_strike_contact()`, but the live match currently adapts existing state and collision code through `src/prototype.py` (`trigger_punch`, `trigger_kick`, `take_hit`, `strike_window_from_manifest`, `strike_total_duration`, and `get_strike_hitbox_spec`). The lab's passing state-machine tests do not demonstrate equivalent match behavior.

**Implementation:**

1. Trace every existing simulation caller and side effect before choosing whether to integrate `StrikeStateMachine` or extract its rules into the existing wrestler state machine. Use one authoritative simulation-tick path; rendering and labs must consume it rather than apply damage independently. Preserve existing match modes and network/replay assumptions if present.
2. Define a per-attack record containing a unique attack ID, move ID, start tick, elapsed active time, prior/current contact point, landed/blocked/whiff result, and target IDs already hit. Reset this record exactly once on a new attack or interruption.
3. At each fixed tick, determine interval overlap with the authored active window. Obtain previous and current attacking limb points in a common world coordinate system and sweep against the defender's hurt volume. If gameplay cannot safely depend on a rendered skeletal pose, derive deterministic simulation-space contact trajectories from the same authored data, and validate their alignment against rendered limbs. Do not read state from a render callback.
4. Apply outcome once: damage, guard stamina, counter bonus, knockdown, reaction, sound/VFX event, and hit-stop. Decide and document whether hit-stop pauses attacker, defender, input buffer expiry, match clock, and other world systems. Never apply the outcome again on another render or collision pass.
5. Match the actual simulation's units and facing conventions. Handle a frame crossing the entire active window and moving targets; test both endpoints and relative motion. Retain a deliberate fallback only where rig data is unavailable, and label it explicitly.
6. Make the lab call the same rule path or expose a thin adapter around it. Keep visualization and debugging separate from gameplay state.

**Verification:** End-to-end match tests for early/late non-contact, a swept crossing, hit, miss, front and rear guard, low/body attacks, counter hit, knockdown, two targets, duplicate prevention, interruption, and identical outcome at 30/60/120 update rates. Compare measured rendered limb and hurtbox positions around contact at several distances and orientations. The match test must assert the actual damage, guard, state and event outcomes, not merely that some damage occurred.

### 1.2 Buffering, whiff recovery, guard and stamina

**Evidence:** The standalone state machine has a 0.16-second input buffer and allows a cancel in follow-through/recovery based on progress even when a move has whiffed. Its `stamina` clamps to zero but does not stop attacks. Live-match behavior must be traced separately.

**Implementation:**

- Specify a per-move cancel policy: confirmed hit, confirmed block, and whiff. Starting policy: allow eligible hit/block cancels at the authored window; retain a buffered whiff input until whiff recovery ends, if still valid. Do not let a cancel erase the whiff penalty. Preserve responsiveness with a configurable buffer and explicit expiry behavior during hit-stop.
- Decide whether stamina limits attacks or affects their cost, recovery, and power. Avoid silently creating a hard lockout at zero. A starting tuning experiment is +15% recovery at low stamina, smoothly interpolated below 25%, with a modest damage reduction; validate it in play rather than treating the numbers as final.
- Centralize guard outcome rules, including facing, target height, guard stamina drain, guard-break threshold, and parry window. In particular, ensure the lab and match do not use divergent formulas. Make a successful parry legible and a failed parry punishable.
- Expose a debug overlay for state, attack ID, normalized progress, active/cancel windows, buffer expiry, stamina, and last outcome.

**Verification:** Test buffered input just before and after expiry, during hit-stop, after hit/block/whiff, and on interruption. Assert recovery duration and no attack before the permitted tick. Test stamina boundaries and guard facing. Run controlled matches against each CPU difficulty, then tune from measured outcomes and player feedback.

## Phase 2: paired animation and rig correctness

### 2.1 Measure the final rendered result

**Evidence:** `grapple_metrics.json` reports large maximum IK target errors, including 20.19 inches on Hogan's piledriver. The gate primarily checks mean error when grip weight is high. The paired pose is further modified by crossfading and `LiveRig.limit_speed()` inside `_live_item()`, after the library's pose calculations.

**Implementation:**

1. In `grapple_library.evaluate_grapple_pair()` and the match rendering path `sim_bridge.rig_pair_sprites()`, expose debug data for each hand: intended socket, full-grip interval, target weight, final world-space hand position, positional error, wrist/hand orientation, and target reachability. Measure after all crossfade, IK, skinning, limiter and root transforms. Distinguish error to an IK target from actual surface contact; draw both.
2. Record per-frame maximum, percentile, mean and timestamp, rather than only mean. Start with a proposed maximum of 3 inches during a fully engaged grip; adjust by move and socket only with a documented reason. Check short release/blend intervals separately. Check both hands independently.
3. Measure attacker and victim minimum skinned mesh height, intended contact with mat or opponent, body intersection proxy volumes, and foot contact. A backbreaker at `p=1.0` should be compared to the attacker's thigh, not assumed to touch the mat.
4. Sample the entire duration at the simulation and render rates, including transitions into and out of lock-up, throw, submission, ground, and getup. Include all 12 throws and four holds for matched and mismatched builds, including Hogan→Owen and Owen→Hogan.
5. Save a machine-readable report and automatically capture frames for the worst errors. Make the grapple lab display sockets, skeletons, contact weight, and numerical errors.

**Verification:** Failing examples must be detected even if their overall average passes. Tests cover both actors' knees and elbows, finite transforms, max grip error, floor penetration, and the intended move-specific impact surface. Inspect worst frames at broadcast and close cameras. Define tolerances only after confirming mesh and socket conventions; do not conceal errors by relaxing thresholds.

### 2.2 Improve paired grips and weight

**Files/functions:** `src/render3d/grapple_library.py`: `_victim_surface_sockets`, `_attacker_grip_hands`, grapple keyframes, `evaluate_grapple_pair`, `evaluate_lockup_pair`, `evaluate_submission_pair`; `src/render3d/live_rig.py`: `_chain_ik` and limb constraints.

**Implementation:**

- For each grip phase, author intended body-relative socket and orientation, an engagement/release envelope, and which hand is constrained. Determine reach using actual rig limb lengths. If the target is unreachable, adjust the paired root/torso alignment within a bounded range before solving IK; do not merely clamp the hand and call it contact.
- Maintain a stable elbow pole vector from the previous frame projected onto the new limb plane. Blend toward an authored preferred pole when the plane is well conditioned; use a deterministic fallback near collinearity. Limit changes in the pole to avoid flips. Handle teleport/reset by clearing history.
- Build a recognizable lift arc with an initial knee/hip dip, torso counter-lean, acceleration, a short supported apex, faster descent, and an impact/recoil. Starting authoring target: 2–4 frames of dip and 2–3 frames of recoil at 60 Hz, adjusted to each move. Preserve one shared timeline for both bodies and establish explicit contact/release events.
- Give the victim active balance loss, controlled arm movement, and a distinct impact reaction. Avoid universally raised, spread arms. Add a brief attacker follow-through appropriate to the move rather than immediate celebration.
- Tune body slam, vertical suplex, powerbomb, and piledriver first, then apply the same checks to all remaining throws and holds. Ensure post-slam recovery and each submission entry/exit are playable and interruptible in accordance with simulation state.

**Verification:** Lab frame review at setup, grip engagement, lift, apex, release, impact and recovery for both height orderings; frame-by-frame contact and clearance tests above. Record full match playback to confirm grip survives the render pipeline. Do not assume visual quality from static contact sheets alone.

### 2.3 Fix rotation limiting and foot transitions

**Evidence:** `sim_bridge.UNLIMITED_CLIPS` exempts punch and kick clips from `limit_speed`; the known-issues claim that live superkick recovery is automatically smoothed therefore needs verification. `limit_speed()` uses a minimum 1/60-second allowance even on repeated draws at the same timestamp. Foot locks are cleared on mode changes in `_live_item()`.

**Implementation:**

- In `LiveRig.limit_speed()` make the allowed angular change a function of actual advancing simulation time; define how zero-time redraws reuse the existing result. Ensure rendering twice cannot advance the pose history twice. Reset on stale or teleported actors. If an authored strike needs an exemption, make it explicit per move/bone and verify the unbounded motion instead of relying on a blanket assumption.
- In `footwork.lock_feet`, `plant_feet`, `crossfade`, `fade_feet`, and `sim_bridge._live_item`, retain a world-space planted foot anchor across state boundaries for a short, bounded release. Start with an 80–120 ms smooth release and stop retaining it when the foot is intentionally airborne or outside reach. Avoid changing root position in a way that desynchronizes simulation collision.
- Preserve or smoothly transfer momentum between idle, walk, run, strike, hit reaction, lock-up, grapple, ground and getup. Consider paired constraints jointly during crossfade so separately blended hands do not detach from the victim.

**Verification:** Identical simulation trajectories at 30/60/120 render rates and with repeated zero-time draws; measure per-bone rotation velocity and world-space foot drift. Capture superkick recovery and run→strike/lock-up→throw/throw→ground transitions. Test turn reversals, near-full limb extension, varying proportions, and long frame gaps.

## Phase 3: identity, match pacing, and move set

### 3.1 Legend-specific kits

**Files/functions:** `src/prototype.py` (`GRAPPLE_TABLE`, `TOWARD_TABLE`, `grapple_move`); `src/render3d/strikes.py` (`select_punch_move`, `select_kick_move`); `src/render3d/style.py`; roster data in `src/roster.py` and move definitions in `src/moves.py`.

Create a declarative per-legend override table with shared fallback. Keys should include context, input, damage phase and optional special state; values should reference valid move IDs and existing animation families. Do not duplicate full move definitions. Validate every reference at startup or in tests. Add small configurable stance, cadence, torso, recovery and reaction variations on shared poses.

| Legend | Gameplay/presentation target | First signature sequence |
| --- | --- | --- |
| Hogan | Broad stance, dramatic comeback | Body slam → leg drop |
| Bret | Deliberate technical chain | Backbreaker → elbow → sharpshooter |
| Owen | Quick movement and counters | Arm drag → spinning heel kick |
| Mr. Perfect | Precise movement and expressive selling | Snapmare → Perfect-Plex |
| Warrior | Running pressure and big gestures | Running lariat → splash |
| DiBiase | Measured heel and shortcuts | Eye rake → sleeper |
| Shawn Michaels | Mobile theatrical setup | Rebound → superkick |
| Macho Man | Coiled stance and crowd-facing buildup | Body slam → flying elbow |

**Verify:** For each legend, test all inputs and damage phases, including thresholds immediately below/at 25 and 50 damage, full special meter, fallback, and CPU selection. Ensure moves are reachable, have appropriate gameplay data and paired animation, and display in the move list. Review real match footage for recognizability without relying on the character model alone.

### 3.2 Lock-up, reversal and pacing

**Evidence:** The mash meter uses `MASH_PER_PRESS = 0.24`, a 0.25-second grace period and 4-second timeout. The last button both contributes to the contest and selects the move. Shared damage phases can abruptly replace available moves, and toward+A/B/X currently resolve to the same phase-dependent selection.

**Implementation:**

- Instrument lock-ups: duration, press rate, stamina and wear, winner, selected move, reversal, and timeout by difficulty. Use this baseline before changing difficulty.
- Separate selection from raw button frequency: latch the most recent eligible move input in a clearly indicated selection window; cap contribution from repeated presses, with a starting experimental cap of five presses/second. Add a visible timed leverage cue with a starting 200 ms window and accessible alternative. Keep deterministic CPU behavior under seeded tests. Tune numbers through playtesting.
- Add clearly telegraphed defender reversal opportunities during appropriate lift/throw setup; successful Guard counters at a defined frame interval, while mistimed Guard has recovery. Ensure no uncounterable loop or unlimited reversal chain. Document whether the attacking player can counter a reversal.
- Consider retaining one stable weak option across damage phases while unlocking stronger options rather than replacing every move abruptly. Present eligibility and special-meter behavior consistently.
- Measure stamina/fatigue, pin kick-outs, submission escape, rope breaks and match length from seeded simulation runs and hands-on tests. Adjust from measured distributions; do not assume the isolated lab state machine represents match pacing.

**Verify:** Deterministic traces for equal and unequal press rates, grace and timeout boundaries, both human slots, CPU difficulty, simultaneous inputs, controller repeat, and accessibility mode. Integration tests for reversal success/failure, interruption, rope breaks and no stuck interactions. Playtest for dominant loops and unintended dead zones.

### 3.3 High-value move integrations

These are proposed bindings, not a verified control map. First trace existing dispatch and resolve conflicts; update the in-game move list and CPU logic. Existing legacy paths should be upgraded or reused where possible. All additions need simulation outcomes, animation, collision/contact, interruption, audio, and integration tests.

| Priority | Move or sequence | Proposed context/input | Implementation and acceptance |
| --- | --- | --- | --- |
| P1 | Macho flying elbow | Opponent down; top rope + X | Extend corner/dive choreography and existing finisher routing; test hit, miss, fall, interruption, safe landing, and broadcast readability. |
| P1 | Hogan leg drop | Opponent down; near torso + X | Upgrade legacy leg-drop path with synchronized impact and ground contact; test out-of-range miss and pin follow-up. |
| P1 | Irish whip rebound/counter | Lock-up Y; defender Guard during return | Extend `_live_whip` and rope rebound; test both rope orientations, reversal, collisions, and interruption. |
| P1 | Bret backbreaker → sharpshooter | Worn grapple B; Ground + X near legs | Use a character override and existing submission; test actual eligibility, body placement, rope break and escape. |
| P1 | Perfect-Plex with bridge | Worn grapple + X for Perfect | Reuse bridge pin path; assert suplex-to-pin transition and kick-out. |
| P1 | Rear waistlock/German | Behind standing opponent + X | Define rear detection and paired entry; test both facing directions and reversal. |
| P1 | Eye rake/low blow | Heel lock-up + Away + A/B | Add an unmistakable tell and appropriate referee/rules reaction if supported; test guard, interruption and recovery. |
| P1 | Lift reversal | Defender Guard in visible setup window | Define per-move cue and counter outcome; test early, valid and late input. |
| P2 | Wake-up taunt | Opponent down; Y outside grapple range | Provide a cancel/interrupt rule and clear special-meter effects; test CPU usage and no conflict with whip. |
| P2 | Pin interruption | Near active pin; A | Integrate with eligible participants and match rules; verify count stops exactly once and illegal participants cannot interfere. |

## Phase 4: animation readability and presentation

### 4.1 Strike silhouettes and reactions

**Files/functions:** `strike_library.evaluate_strike`, `evaluate_hit_reaction`, move keyframes; `strikes.strike_pose` and `hit_reaction_pose`; match reaction routing in `prototype.take_hit` and `sim_bridge._live_strike`.

- Use the stills as starting hypotheses: the jab has limited visible body preparation; hook, forearm and lariat have similar wind-up silhouettes; superkick reads closer to a front kick from the supplied angle. Compare real moving footage before editing.
- Give hook a distinct shoulder/hip sequence, forearm a recognizable elbow-leading path, lariat a run-driven torso and extension, and superkick a clear chamber and side-on extension. Preserve non-striking arm intent and support-foot contact. Do not simply increase every joint angle.
- Each reaction profile should have a clearly timed impact, directional torso/head recoil, support-foot response where appropriate, recovery and a defined displacement policy. Gameplay displacement should be authoritative; animation must not move the visible body away from the hurtbox without reconciliation.
- Tune hit-stop and sound after contact synchronization. Starting experiments should be recorded per move, then judged at full-ring camera and normal speed. Retain whiff recovery readability.

**Verify:** Record every strike and all nine reactions at broadcast zoom from four camera quadrants, plus slow-motion diagnostic footage. Test contact-time alignment, guard arm, support-foot drift, joint limits and reaction completion. Include actual match hit, blocked hit, whiff and counter, not only lab pose samples.

### 4.2 Legacy choreography, pins and submissions

**Files/functions:** `src/render3d/choreo.py`, `sim_bridge._live_corner`, `_live_whip`, `_live_bridge_pin`, `_live_submission`, and `rig_pair_sprites`.

- Trace finisher and interaction routing end to end. `rig_pair_sprites()` currently checks `choreo.keys_for()` before the new grapple lookup; ensure a new grapple library move is reachable without an unrelated legacy key requirement, while preserving intended fallback behavior.
- Add explicit setup, contact, release, impact and recovery events to the highest-value legacy paths. Ensure each paired interaction shares one simulation-owned timeline. Do not let a visual hold delay a simulation result.
- Add distinct near-fall and struggle beats driven by actual count/escape progress. Include interruption, rope break, referee visibility, and state cleanup. Coordinate camera and VFX with authoritative impact events.

**Verify:** For each upgraded path, test entry/exit, missing animation fallback, both actor orders, interruption at every phase, outside-ring/floor rules, and visual contact. Assert an escape or pin resolution is not delayed by animation. Record at default camera and inspect at close range.

## Test and evidence matrix

| Layer | Required coverage |
| --- | --- |
| Unit | Window boundaries, collision sweep, duplicate IDs, buffering, hit-stop clock policy, cancel/whiff rules, guard, stamina, deterministic move resolution, IK degeneracies. |
| Paired pose | Every throw and submission; full timeline; both height orders; maximum per-hand socket error, orientation, mesh floor clearance, joint limits, finite matrices, contact/release continuity. |
| Match integration | Human and CPU inputs; hits, blocks, misses, counters, lock-ups, reversals, damage-phase selection, finishers, rope interactions, pins, submissions, interruptions and cleanup. |
| Timing | Fixed-step equivalence across 30/60/120 update schedules, render-rate variation, frame crossing of active window, repeated same-timestamp rendering, stale state reset. |
| Visual | Broadcast and close view; all strike and reaction families; representative grapples and all holds; camera quadrants; mismatched rigs; transitions and worst measured contact frames. |
| Playtest | Responsiveness, move discoverability, CPU fairness, mash accessibility, match pacing, dominant loops, whiff punishment, signature identity, and pin/submission drama. |

Use deterministic seeds, record commands and actual results, and distinguish tests executed from tests only proposed. Keep the existing gates, but extend them to assert behavior rather than only finite matrices or averages. Avoid changing golden baselines until a reviewer has inspected the before/after evidence.

## Suggested delivery sequence

1. Baseline, reproducibility, and a trace of the actual match path.
2. Authoritative strike integration and end-to-end tests.
3. Final-render grip and transition instrumentation; repair highest-error moves and limiter behavior.
4. Foot planting and paired pose improvements across all move families.
5. Legend kits, lock-up/reversal design, and the first three signature integrations.
6. Remaining prioritized moves, reactions, pin/submission polish, and full playtest.

For each change, provide a concise record of files/functions changed, root cause, design decisions, test commands and results, screenshots/video locations, and unresolved limitations. Do not report the entire roadmap complete until match integration, visual checks and playtesting have actually been performed.
