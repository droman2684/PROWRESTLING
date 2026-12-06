# Non-grappling combat and environmental collision: audit and implementation handoff

**Audience:** Antigravity implementation agent  
**Audit date:** 2026-12-02  
**Scope:** Current working tree, including uncommitted changes. The requested deliverable is this plan; no gameplay fixes are claimed here.

## Objective and guardrails

Make punches, kicks, stomps, running strikes, aerial and ground attacks, weapon strikes, reactions, and impacts with the ring and props feel physically coherent and play consistently. A wrestler who runs or is driven hard into a steel cage should take damage, react, and produce one readable impact. Preserve classic sprite mode, the 3D exhibition/prototype path, existing match rules, saves, controls, AI, and multiplayer modes. Do not replace a working rules system with a renderer-owned one.

This repository has substantial existing uncommitted work. Inspect the actual working tree and preserve it. This report is a code audit, not a claim that all animations were visually inspected or every match mode played. Treat visual problems below as inspection targets where explicitly labeled.

## Executive findings and priorities

| Priority | Finding | Evidence and consequence |
|---|---|---|
| P0 | Live matches and the strike lab do not share one full contact resolver. | `src/main.py:2285` uses swept simulation boxes from `collision_shapes.py`; `render3d/strike_combat.py:268` has a separate optional limb sweep, range, facing and posture evaluator. `prototype.py:1255` adapts some box dimensions but does not call that evaluator. Lab success alone does not prove hand/foot-to-body match contact. |
| P0 | Visual and simulation strike clocks can diverge. | `sim_bridge.py:1401` locally holds visual time on hit; `prototype.py:1150` supplies library windows to simulation; final joint speed limiting and targeting can move the rendered limb independently. Establish and test one contact event and documented clock policy. |
| P0 | Cage impacts exist, but depend on side and path. | `main.py:2138` applies 4.2 scaled damage for depth-wall velocity above 95; `main.py:2172` uses running/fall state or horizontal speed above 165 and a different recoil. `match_manager.py:1871` and `:2469` separately add 4.5 scaled throw damage. Corner double impacts, repeat contact, normals, and simultaneous throw/clamp ownership require verification. |
| P1 | Standing, ground, running and weapon attacks use different dispatch and hitbox paths. | `collision_shapes.py:285`, `main.py:2307`, and `prototype.py:1255`: library-based hitbox overrides cover non-momentum punch/kick, while running, stomp, drops, dive and weapons retain separate boxes. Verify timing, reach, facing, posture, priority and damage for each; do not assume the 22 library moves cover them. |
| P1 | Renderer can select/write move identity. | `sim_bridge.py:1458` and `:1500` select or assign `live_strike_id` as a fallback. Selection must be simulation-owned before collision; render frequency must not change outcomes. |
| P1 | Animation quality and game reachability need a full in-match inventory. | The 22 library definitions and eight named 3D kits do not prove every move is reachable or visually correct across sprite fallback, both actors, AI, camera angles and body sizes. `get_strike` silently falls back to straight punch (`strike_library.py:2873`). |
| P2 | Environment contact is fragmented. | Rope/corner logic in `main.py`, throw contacts in `match_manager.py`, actor contacts in `collision.py`, ladder proximity in `main.py:4597`, and debug trigger shapes in `collision_shapes.py:417` have different policies. Document deliberate differences and consolidate impact events without flattening distinct gameplay. |

## What is present today

### Paths and ownership

* Classic and 3D use `main.MatchSimulation` and its fixed tick for match state; `play3d.py` enables the prototype and `sim_bridge.py` renders that simulation. Read the actual launch path before changing common code. `prototype.py:808` patches engine methods, including strike selection, guard handling, active windows and reach; its own opening comments contain stale restrictions, so verify runtime behavior rather than trusting comments.
* `main.Wrestler.trigger_punch`, `trigger_kick`, `trigger_stomp`, `trigger_elbow_drop`, dive and related state updates own gameplay state. `anim_manifest.py` defines legacy timelines. The prototype supplies per-library standing strike/stomp windows and recovery; classic paths continue to use their manifests.
* `collision_shapes.py` defines local hit/hurt boxes, active-interval overlap and swept box collision. `main.py` queries candidates and `collision.py:676` gathers them before resolving priority, mutual trades and multi-target sweeps. Respect team, active role, busy interaction and ring-zone filters.
* `render3d/strike_library.py` contains **22** authored strike definitions: jab, straight punch, right/left hook, forearm smash, uppercut, chop, slap, overhead club, body punch; low/front/side/roundhouse kick, big boot, superkick, knee lift; standing stomp; running lariat, running big boot, flying forearm and dropkick. `strikes.py:85` selects moves by direction, combo, legend and context; availability is not the same as reachability.
* `strike_combat.py` provides a state machine, optional swept limb collision, guard/parry, stamina and outcomes. Prototype's `take_hit` shares some guard/stamina logic and attack records, while the main swept box path remains responsible for detecting contact. The standalone tests exercise both, but do not establish complete geometric parity.
* `sim_bridge.py` evaluates live poses and hit reactions; `_ring_pose` handles stomp and legacy ring actions. Sprite animation selection lives in `main.py:2410`, `anim_manifest.py`, `animations.py`, and `sprite_loader.py`. Ground elbow/knee/leg/fist drops, corner attacks, dives, special strikes and weapons must be audited separately from library poses.
* `collision.py` includes swept running-body contacts, iterative push separation and ladder-base deflection. `ring.py` supplies rope bounds, cage walls, shakes and props; `match_manager.py` separately controls paired throw impacts and cage bonus. `main.py:4597` tips a standing ladder on proximity for specified running/fall states. `arena.py:223` renders cage geometry outside the ropes; compare that to simulated bounds using the actual 2D-to-3D transform before changing either.

### Concrete risk inventory

1. **Contact geometry:** main strike hitboxes are boxes, not necessarily the rendered limb. The lab evaluator only performs a limb sweep when both world points are supplied; otherwise it accepts a range/height surrogate. State exactly which path is authoritative, including minimum/maximum range, facing and grounded filters. Do not make optional debug data silently decide gameplay.
2. **Timeline boundaries:** `strike_active_in_interval` considers an entire tick's overlap with the active interval. Check fast crossing, interpolation, hit-stop and missed windows; test the final pose at the actual contact event. A visual freeze that does not freeze gameplay must be explicitly reconciled, not accidentally applied twice.
3. **Attack identity:** prototype stores an `AttackRecord` on punch/kick; legacy `attack_has_hit` and `attack_hit_ids` also gate hits. Verify reset, interruptions, re-entry, multi-target sweeping and blocked/parried outcomes; eliminate stale move IDs from prior actions. `take_hit` consumes a record only after the collision candidate arrives, so direct unit calls alone do not validate the full route.
4. **Selection versus animation:** `sim_bridge._live_strike` reads `live_strike_id`, may select a fallback, and sets it while rendering. Record reachability from real input and CPU, not just selection function calls. Verify lower-body left/right, height, support foot, stance recovery, move-specific reactions and actual contact for all 22 moves. Treat hook/forearm/lariat silhouette similarity and superkick readability as visual hypotheses, not confirmed defects.
5. **Stomps and drops:** grounded tests must target an actual downed hurtbox, including target wake-up during the active interval, different facing directions and body locations; no hit on a standing or unreachable target. Audit elbow, knee, fist and leg drops, including miss/landing recovery and interruptions. Review any special or finisher overrides independently.
6. **Running and aerial:** trace lariat, forearm, big boot, dropkick, top-rope/cage/apron dives, and corner splash/10-punch through actual state, animation, contact and recovery. Verify correct landing and missed-attack risk; do not let height exemptions, momentum or previous attacks cause tunneling or invulnerability.
7. **Weapon hits:** chair, kendo, bell hammer and carried ladder have distinct hitboxes and rules (`collision_shapes.py:310`, `main.py`, `match_manager.py`). Test pickup/drop, swing/contact/whiff, simultaneous attacks, DQ/ref visibility, outside-ring filtering and cleanup. Do not treat a weapon as a barehanded library strike merely because it uses `punch` state.
8. **Cage sides and corners:** depth walls check `abs(vy)>95` and standing status; horizontal walls additionally accept rope-running or falling and use `abs(vx)>165`. These thresholds are in simulation coordinates and are not directly comparable without conversion. Both axes can trigger during the same corner update. Later 3D cage renders at `RING_HALF + 8`, while sim collision uses ring bounds; measure screen/world alignment. `cage_hit_event` is a presentation flag, not a unique impact ID.
9. **Ropes, turnbuckles and prop contacts:** inspect free-facing and legacy rope rebound; corner whips/stuns; outside/apron transitions; ring steps; ladder base and tip; floor landings; wrestler/wrestler running collisions; referee and crowd boundaries. Define which contact can hurt, which simply redirects, and what happens during climb, interaction, dive and invulnerability. Do not infer physical support from a drawn prop.
10. **Feedback and attribution:** audit damage, body wear, hit direction, attacker credit, state transitions, SFX, VFX, crowd and camera per event. A whiff must not play a flesh impact; block/parry must not show a clean hit; collision effects must fire once. Confirm behavior after match end and during replay/hit-stop.

## Implementation specification

### Phase 0: reproducible baseline

1. Record commit and dirty status without modifying unrelated files. Trace each real launch: classic (`launch_game.bat` / `main.py`), 3D exhibition (`play3d.py` and prototype), striking lab, and available sprite/billboard fallback. Record fixed timestep, coordinate conversion (`sim_style.py`, `ring_spec.py`), actor radii, boundary normals, and match-rule setup.
2. Produce a move coverage table with ID, input/AI route, match modes, selected state, duration and active interval, collision source/shape, target posture, damage source, animation source, hit reaction, SFX, recovery and fallback. Include all 22 IDs plus legacy ground drops, dives, corner strikes, weapon attacks and finishers that are strikes. Label unreachable/unknown after tracing, not by inference from the data file.
3. Capture deterministic 60 Hz logs for hits, blocks, parries, whiffs and the cage on each wall and corner. Capture actual in-match video or frame sequences at normal speed and slow motion, camera quadrants and three representative body sizes. Save tool commands, seeds and artifact paths; identify any unsupported rig or fallback.

### Phase 1: authoritative strike lifecycle

1. Select and latch move/context once in simulation at attack initiation. Store a unique attack ID, start tick, active interval, hit targets, posture/zone eligibility, interruption/whiff and outcome. Keep renderer read-only with deterministic fallback for missing assets, and report invalid IDs during validation instead of silently masking mistakes.
2. Choose one simulation-side resolver, or a clearly specified adapter over the existing swept boxes and shared rules. Make it deterministic and available to classic and prototype without changing their established move kits unintentionally. Pose-derived sweeps, if adopted, must use deterministic simulation-side joint sampling, the same coordinate units and active interval, and not depend on the display/render pass or rig availability. Preserve simultaneous exchanges, target priority, teams, breakup and documented multi-hit/sweep semantics.
3. Process an active interval crossed between ticks, including moving attacker and defender, with an impact time and explicit duplicate-hit policy. Reject contacts outside active time, eligible posture, ring zone and intended reach. Define facing, guard direction, invulnerability and height-band behavior consistently; ensure a block/parry is distinct from a hit. Keep legacy weapon and ground attack rules explicit.
4. Emit one simulation-owned contact result carrying attack ID, target, tick/time, point, direction, outcome, damage and reaction. Apply damage/credit once; route existing SFX, VFX, HUD, crowd, camera and reaction from it. Define simulation vs visual hit-stop and allow input buffering only according to documented rules. Reset records on interruption, reset and subsequent attacks.
5. Animate wind-up, extension/contact, follow-through and recovery from the same move and simulation progress, including whiffs, blocks and interruption. Retarget only within a bounded reach; do not stretch to make an out-of-range strike look valid. Measure final rendered limb after IK, foot planting and speed limit, not just authored keyframes. Keep fallback sprite timing aligned to its own manifest.

### Phase 2: environment contact and damage

1. Introduce a simulation-side environment impact result with actor, surface ID/type, position, inward normal, tick, relative normal speed, source/cause, owner/attribution and unique contact episode. Resolve swept movement against relevant physical surface using pre-clamp position and velocity; first confirm perspective geometry and feet/body extents in each mode. Prevent penetration while permitting intended cage climbs, ring exits, dives and rope rebounds.
2. For steel cage, use the same normal-speed policy for all four walls, with a safe low-speed walk/press threshold and a tuned damaging run/whip threshold. A qualifying impact applies a bounded, tuned damage amount, interrupts or transitions to an appropriate directional stagger/fall, cancels or redirects outward velocity, rattles cage and emits one clang and one visual effect. Distinguish voluntary running, whip/throw and fall where design requires it. Set starting values only after measuring existing pixel/s speeds and playtesting; existing 4.2/4.5 damage values are baselines, not automatic additive bonuses.
3. Choose one owner for each throw/cage contact: paired choreography may request an impact, but generic boundary handling and throw bonus must not both damage the same physical impact. Preserve attacker credit and apply only one effect for a corner contact (select earliest surface or combine simultaneous normals). Re-arm only after separation or a new inbound impact; holding into a wall must not farm damage, sounds or effects. Slow movement and tangential wall sliding should not cause damage.
4. Specify rope rebound, turnbuckle pad crash, post, floor, apron, steps, ladder, wrestler-body and referee responses in a surface matrix: blocking, damage, velocity response, state, ownership, feedback, and allowed match modes. Keep cage escape, inward airborne dives, rope breaks, rumble elimination and ladder climbing functional. Determine whether existing ladder impacts actually damage the runner before changing behavior. Do not award a ladder-tip hit solely because two objects happen to be close after a teleport.
5. Add a debug overlay/log for actual hitboxes, hurtboxes, limb samples if used, wall bounds/normals, speed and event ID, with no gameplay side effects. Verify cage mesh alignment in both views and keep units centralized.

### Phase 3: animation and feel pass

For each family below review full-speed gameplay and frame-by-frame contact from front, side, rear and broadcast views. Check facing symmetry, mismatched heights, contact point, floor/foot penetration, support-foot drift, limb limits, transition continuity and interruption. Record measured errors and visible evidence; agree tolerances in pixels/inches after baseline rather than claiming a universal target.

| Family | Required review and implementation intent |
|---|---|
| Jabs, crosses, hooks, uppercuts, body punches | Clear shoulder/hip sequencing, correct striking side and target height, distinct wind-up and recoil, guard and opponent reaction. |
| Chops, slaps, clubs, forearms | Distinct hand/arm silhouette and arc; chest/head target; matching flesh or guard sound. No assumption of finger bones on rigs that lack them. |
| Low/front/side/roundhouse kicks, knee, boot, superkick | Chamber, support foot, extension, appropriate height and retract; ensure reach and contact match the chosen move; test both facing directions. |
| Stomp and ground drops | Foot/elbow/knee/leg/fist hits the downed target at contact; safe mat landing and distinct miss; target may get up or move. |
| Running attacks and corner strikes | Momentum, approach, contact and recovery connect smoothly; use correct selected move and interruption behavior. |
| Dives, weapons and non-grapple finishers | Takeoff, trajectory/prop hand placement, hit or miss, landing, recovery and actual rules; do not regress sprite fallbacks. |
| Hit, block, parry, cage/prop and floor reactions | Correct direction and body region, match state and damage, no artificial sliding or recovery snap, visual outcome agrees with simulation. |

## Three proposed match types

These are additions, not claims that the repository already implements them. Existing Iron Man, No DQ, cage, ladder and gauntlet features should be reused where appropriate. Implement sequentially after the impact foundation; keep modes discoverable and optional.

### 1. Last Man Standing

Two wrestlers; no pinfalls, submissions or count-outs; referee counts to ten while a wrestler is down. A wrestler who returns to a valid standing state before ten breaks their count; both down can be counted independently, with a documented simultaneous-ten draw. Define whether ropes, apron and ringside count; recommended first version counts anywhere in the playable area and pauses during referee incapacitation. Disable DQ by default. HUD shows individual count and a clear rise cue. CPU should seek knockdowns and exploit recovery windows. Add rules preset, setup, result reason, commentary and save/report handling. Test nine-to-ten boundary, rise on count tick, both down, simultaneous recovery, interruptions, pause, outside-ring and victory cleanup.

### 2. Tables Match

Two wrestlers, no DQ or count-out; first wrestler to put the opponent through an eligible set-up table wins. Add a table prop with carried, placed, standing, broken and reset states; placement must be valid and non-overlapping. Require an opponent-caused qualifying high-impact move through the table, using one event that proves victim/surface/attacker; merely touching, stepping onto, or the owner falling through it does not win. Define legal diving and corner cases in the mode rules before implementation. Add table placement/interaction controls, break animation and sound, CPU placement/attack, result and cleanup. Test edge hits, attempted invalid placement, self-break, simultaneous breaks, already-broken table, stale attribution and no duplicate victory.

### 3. Falls Count Anywhere

Two wrestlers; pinfall or submission wins in ring or supported ringside zones, with no count-out and no rope break outside the ring. Default to no DQ for a clear brawl identity; allow a rules toggle if the existing setup permits it. Extend pin/submission legality, referee pathing/count visibility and escape to outside zones, using existing match-manager result logic. Support existing steps and weapons; add sensible camera framing, ring re-entry and CPU pursuit. Test ring/apron/floor boundaries, referee obstructed or down, rope break only where legal, pin interruption, DQ toggle, camera, and return to ring. Avoid promising backstage areas until their geometry and navigation exist.

## Acceptance and test matrix

* **Unit and deterministic simulation:** every strike's start/active/end boundaries, short-window crossings, target posture/height/range/facing, block/parry/counter, unique ID, interruption, whiff, recovery and state reset; finite pose/joint transforms. Test 30/60/120 render schedules over fixed simulation ticks, repeated render calls at same tick and headless operation. Assert outcomes, not only no crashes.
* **Full match integration:** human P1/P2 and CPU; every reachable family, 2D and 3D, mixed rig/fallback, ring/ringside, tag/multi-person, simultaneous trades, single/sweep targets, weapon DQ and pin/interaction breakup. Exercise actual input to actual damage, animation and feedback. Test unsupported/unreachable moves explicitly and report them.
* **Environmental:** each cage side/corner with slow, tangential, threshold-edge and fast movement; run, whip, throw, fall, aerial inward/outward and climb; one damage/effect per episode, proper attacker credit, no farming on sustained pressure, no teleport false positive, frame-rate equivalence. Verify no double charge when the throw and wall systems overlap. Repeat representative tests for rope, turnbuckle, ladder, steps, floor and body contacts, plus cage escape and ordinary ring boundaries.
* **Visual and audio:** capture contact frames and real-time clips for all families across four viewpoints, hit/block/miss, different builds and fallback art; quantify final rendered contact and support-foot movement. Check correct flesh/guard/metal/mat sounds and one-shot VFX. Report inspection limits and unresolved clipping.
* **Mode and regression:** each proposed mode's complete win/loss/draw, UI/setup, AI, results, reset and rematch. Run existing focused collision, striking, render, weapons and mode gates and relevant broader suite; write behavior-oriented tests for new requirements. Keep deterministic seeds and list exact commands/results. Do not label visual/playtest work passed without actually performing it.

## Baseline checks performed for this audit

* `.\.venv\Scripts\python.exe tests\test_striking_mechanics_gate.py` — **passed**, all nine script gates. Includes 22 library definitions, state-machine and collision unit checks, stress and some live simulation checks; it does not by itself establish rendered contact accuracy or every move's reachability.
* `.\.venv\Scripts\python.exe tests\test_render3d_phase10_gate.py` — **passed**, all six gate groups, including 3D cage climb and cage/ladder rendering; this does not test cage impact damage.
* `.\.venv\Scripts\python.exe -m pytest tests/test_striking_mechanics_gate.py tests/test_phase2_contact_gate.py tests/test_render3d_phase10_gate.py -q` — **could not run**: this virtual environment has no `pytest` module. These repository gate files also expose direct script entry points.
* No comprehensive frame-by-frame visual inspection or full manual match playtest was performed in this audit. Treat the above as a code-based baseline, not full visual certification.

## Delivery requirements for Antigravity

Implement in phases, preserving existing user changes. Deliver the move/surface inventories, code and tests, precise commands and results, event/ownership design, before/after captures and measured animation issues, and an explicit list of unsupported cases. Provide a short playtest report on responsiveness, cage fairness, CPU usage and each new match type. Do not mark the work complete until the actual game paths and acceptance cases above have been verified.
