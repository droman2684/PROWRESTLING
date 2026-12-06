# Phase F Prep — Evidence-Ranked Audit Findings

All findings below are **Confirmed** by code trace, Phase B telemetry, and Phase C3 isolation experiments.

---

### ANIM-001 — Linear XYZ joint-position blending collapses forearm length and triggers 1,970–3,600 °/s forearm whips & elbow collapse (6.2°)
- **Severity:** Critical
- **Status:** Confirmed
- **Scenario and reproduction:** `B03` (walk stop), `B04` (backpedal/sidestep), `B05` (start/stop), `B06` (turns), `B07` (walk->run->walk), `B14` (getup), `B16` (rapid changes). Run `anim_audit_lab.py --tag baseline`.
- **Affected rigs/states:** All 28 `LiveRig` characters; all non-IK arm transitions (`walk`, `run`, `sidestep`, `backpedal`, `stance`, `getup`).
- **First pipeline stage where defect appears:** `footwork.py:crossfade()` (line 466) and `footwork.py:locomotion()` (lines 164, 180–195), amplified by `live_rig.py:bone_mats()` (lines 666–685).
- **Evidence:**
  - `diag_forearm_spike.py` on `B06` f=60–72: `|haR - elR|` collapses from 11.2 in to **5.84 in** during `walk` (due to linear XYZ blend with staggered `stance` guard) and further down to **4.12 in** during `walk -> sidestep` crossfade, then stretches to **14.12 in**.
  - Baseline telemetry: `B04/B05/B07` hit the hard **3,600 °/s** joint limiter on `LeftForeArm`/`RightForeArm`; `B07` elbow angle collapses to **6.2°**! `B03` hits **1,970.4 °/s** on walk-to-idle stop.
  - Phase C3 isolation (`C3_B03_no_footwork`): disabling footwork drops walk `ArmP95` from `272.4` to `48.3 °/s`.
- **Root cause:**
  1. `FW.crossfade` linearly interpolates world-space XYZ of `sh`, `el`, `ha` independently. When transitioning between arms-down (`walk`) and arms-up (`stance`/`sidestep`/`run`), `ha` travels on a straight chord that passes near or through `el`, shrinking `|ha - el|` near zero and reversing `ha - el` by ~180° in 2 frames.
  2. `FW.locomotion` blends `walkj` with staggered `stance` (`base`) via linear XYZ (`base + (walkj - base) * amp` and guard blend), and `backpedal`/`sidestep` add raw XYZ offsets to `el`/`ha` without preserving upper-arm/forearm segment lengths.
  3. `LiveRig.bone_mats` retargets non-IK arms via raw `_rot_between(follow[:,1], dirv)` without an anatomical minimum-angle or anti-parallel singularity guard.
- **Proposed minimal correction:**
  1. Add a lightweight hierarchical/segment-length-preserving pose blender (`_blend_hierarchy`) used by `FW.crossfade` and `FW.locomotion` guard blending: linearly blend root/torso positions, then **spherically/directionally blend child bone vectors** (`sh->el`, `el->ha`, `hip->kn`, `kn->an`, `neck->head`) preserving segment lengths so `ha` can NEVER pass through `el`.
  2. Remove asymmetric `stance` extrapolation in `FW.locomotion` (`amp` should scale gait stride cleanly without blending into staggered guard arms on every walk frame).
  3. In `LiveRig.bone_mats`, clamp non-IK elbow flexion (`LeftForeArm`/`RightForeArm`) to an anatomical range (min ~32° interior angle, preventing anti-parallel 180° `_rot_between` flips).
- **Gameplay/asset risks:** Low — visual pose layer only; zero changes to hitboxes, damage, or sim timing.
- **Acceptance criteria:** `B03/B04/B05/B06/B07/B16` `ArmMax < 900 °/s`, `ArmP95 < 400 °/s`, `ElbMin >= 30°`, and all existing strike/grapple/P0 gates remain PASS.

---

### ANIM-002 — Neck/head instability from 3 competing writers on hit, instant `tie` snap, and erratic idle glances/fidgets
- **Severity:** Critical
- **Status:** Confirmed
- **Scenario and reproduction:** `B01` (idle), `B04` (backpedal/strafe), `B06` (turns), `B11` (receive hits), `B12`/`B13` (grapple/tie entry).
- **Affected rigs/states:** All 28 rigs; `idle`, `walk`, `hit`, `body_hit`, `tie`, `grapple`.
- **First pipeline stage where defect appears:** `headlook.py:update()`, `sim_bridge.py:1880`, and `alive.py:73-75, 130-131`.
- **Evidence:**
  - `B11` (hit): `NeckMax = 664.2 °/s`, `NeckP95 = 130.8 °/s`; disabling `headlook` (`C3_B11_no_headlook`) drops `NeckP95` to **57.9 °/s** (-56%).
  - `B12`/`B13` (grapple/tie entry): `NeckMax = 613.2` / `703.2 °/s` because `sim_bridge.py:1880` skips `headlook.update()` when `clip == "tie"`, dropping `look` to `None` in 1 frame and leaving `head.yaw/pitch/t` stale.
  - `B01` (idle): `NeckP95 = 37.3 °/s`, `NeckMax = 73.5 °/s`; disabling `headlook` (`C3_B01_no_headlook`) drops `NeckP95` to **4.3 °/s** (-88%).
  - `headlook.py:129` uses non-deterministic `id(w) + int(t * 10)` parity for hit-snap impulse (`vy += ±9, vp += ±10 rad/s`), stacking on top of `SK.hit_reaction_pose` and `feel.live_recoil`.
- **Root cause:**
  1. Three simultaneous neck writers on hit (`hit_reaction_pose` + `live_recoil` + `headlook` hit impulse).
  2. `sim_bridge.py:1880` gates `headlook.update()` with `clip != "tie"`, causing a 1-frame discontinuity on tie-up entry and stale spring state on exit.
  3. `headlook.py` lacks angular velocity clamping, uses wide limits (`±70°` yaw, `-45°` pitch), and snaps `target_point` abruptly during idle glances or close-range pass-bys (`atan2` discontinuity when `horiz` is small).
  4. `alive.py` applies out-of-phase breathing shear (`lag - b`) between `head` and `neck` and a large 2.4-inch `neck_roll` lateral translation while `headlook` is active.
- **Proposed minimal correction:**
  1. Always run `headlook.update()` for solo wrestlers (including `tie`, `hit`, `body_hit`), letting `target_point()` return `None` during `tie`/`hit`/`body_hit`/`fall`/`down` so the spring smoothly returns to `(0, 0)` instead of snapping or adding a competing hit impulse!
  2. Calibrate `headlook.py`: `YAW_LIMIT = 48°`, `PITCH_UP = 18°`, `PITCH_DOWN = -28°`, critically damped `OMEGA = 7.5`, `ZETA = 1.05`, velocity cap `MAX_VEL = 4.2 rad/s`, and smooth target fade-out at very close range (`horiz < 18 in`).
  3. In `alive.py`, reduce `neck_roll` amplitude to subtle natural range (`0.9 in`) and keep `head` aligned with `neck` breathing (`dz` matched, minimal pitch bob).
- **Gameplay/asset risks:** None (purely visual).
- **Acceptance criteria:** `B01` `NeckP95 <= 15 °/s`, `B11` `NeckP95 <= 70 °/s`, `B12/B13` `NeckMax <= 250 °/s`, `B04/B06` `NeckP95 <= 90 °/s`.

---

### ANIM-003 — Planted foot sliding (12–73 cm) and short-leg IK saturation (`owen` 30 cm) during walk, backpedal, sidestep & turns
- **Severity:** High
- **Status:** Confirmed
- **Scenario and reproduction:** `B03` (12.25 cm), `B04` (73.30 cm), `B06` (55.45 cm), `B07` (42.08 cm), `B15` (62.34 cm), `B18_owen` (30.01 cm).
- **Affected rigs/states:** All rigs (worse on shorter rigs like `owen`); `walk`, `backpedal`, `sidestep`, `run`, `rope collision`.
- **First pipeline stage where defect appears:** `footwork.py:locomotion()` & `footwork.py:lock_feet()`, interacting with `live_rig.py:_leg_ik()` reach clamping.
- **Evidence:**
  - `B03` baseline: `Drift95 = 12.25 cm`; `B18_owen` (70 in, 29.8 in leg): `Drift95 = 30.01 cm`.
  - `B04` baseline: `Drift95 = 73.30 cm`; `B06`: `55.45 cm`; `B15` (pushing against ropes): `62.34 cm`.
  - `diag_feet.py`: `soleL` max 4.80 in vs `soleR` max 6.67 in (asymmetry from blending `P.walk` with staggered `stance`).
- **Root cause:**
  1. `FW.lock_feet` pins a foot's world XY (`la`) on contact, but NEVER releases or bounds the lock when the locked foot falls behind the hip beyond the model's leg reach (`(l1 + l2) * 0.95`) — causing `_leg_ik` to saturate and drag the locked foot across the mat (especially on shorter wrestlers like `owen` and during turns/backpedal/sidestep/rope pushes).
  2. `FW.locomotion` blends `P.walk(u)` with staggered `stance` (`base`), creating left/right height asymmetry (`4.8` vs `6.7 in`) and distorting gait stride vs `cycle_in("walk")`.
  3. In `FW.sidestep`, `lock_feet` uses `contact = {"R": ph_s >= 0.5, "L": (ph_s + 0.5) % 1.0 >= 0.5}`, which stays locked across direction reversals and turns (`B04`/`B06`), dragging the anchor up to 73 cm!
  4. In `B15` (ropes), `w.state` remains `"walk"` while collision stops displacement (`vel ~ 0`), yet `amp = max(0.90, ...)` keeps playing a full-stride walk in place!
- **Proposed minimal correction:**
  1. In `FW.locomotion`: scale stride cleanly around neutral standing pelvis/legs (NOT staggered fighting stance!) and let `amp` scale smoothly down with low speed (`speed / WALK_SPEED_IN` down to `0.25` when blocked against ropes/opponent instead of flooring at `0.90`!).
  2. In `FW.lock_feet`:
     - Add a **reach-aware unlock** (if horizontal distance from hip to locked ankle exceeds `0.88 * model_leg_reach` or exceeds `1.15 * cycle_stride_half`, smoothly release the lock into swing/step rather than dragging!).
     - Reset stale locks cleanly on locomotion mode switch (`walk <-> backpedal <-> sidestep`) and on sharp facing turns (`> 35°` since lock start) so `sidestep` never drags an old anchor!
     - Tighten `CONTACT_IN` from `1.0 in` to `0.65 in` so swing feet don't lock prematurely before landing.
  3. Improve `backpedal` and `sidestep` foot kinematics so knees don't hyper-flex like a flamingo on backpedal and sidestep steps stay grounded and natural.
- **Gameplay/asset risks:** Low — preserve `test_p0_movement_realism_gate.py` gate 9 (`walk cadence 1.34 cyc/s, 60.8in swing, pre-grapple circling`). Must verify gate 9 passes!
- **Acceptance criteria:** Significant reduction in `Drift95` across `B03`, `B04`, `B06`, `B07`, `B15`, `B18_owen`, `B18_vader`, symmetric L/R foot clearance, and all P0 gates PASS.

---

### ANIM-004 — Idle `shake_arms` fidget oscillates hands at 5.4 Hz (`34 rad/s`), causing unnatural idle arm jitter
- **Severity:** Medium
- **Status:** Confirmed
- **Scenario and reproduction:** `B01` (idle 10s).
- **Affected rigs/states:** All rigs in `idle` when opponent is far (`calm > 0`).
- **Evidence:** `B01` `ArmMax = 162.2 °/s`, `ArmP95 = 50.9 °/s` -> drops to **`5.1 °/s`** when `alive` is disabled (`C3_B01_no_alive`). Code at `alive.py:71`: `math.sin(t * 34.0 + ...)`.
- **Root cause:** High-frequency (`34 rad/s` = 5.4 Hz) raw Z offset on `haL`/`haR` during `shake_arms` fidget without preserving forearm length.
- **Proposed minimal correction:** Replace the 5.4 Hz hand vibration with a calm, natural shoulder-roll / loose-arm relaxation (`10–12 rad/s` gentle sway, smaller amplitude) and keep fidgets anatomically bounded.

---

### ANIM-005 — Running clothesline hardcodes `dt = 1/60` in `sim_bridge.py:1586`
- **Severity:** Low
- **Status:** Confirmed
- **Evidence:** `src/render3d/sim_bridge.py:1586`: `FW.locomotion(rig, st, facing, 1.0 / 60.0, ...)` instead of actual `dt`.
- **Proposed minimal correction:** Pass the actual frame `dt` computed in `_live_strike`.

---

### ANIM-006 — 120 FPS duplicate sub-frame redraws double reported angular speed spikes (`B17_120fps`)
- **Severity:** Low (Diagnostic / Presentation smoothing)
- **Status:** Confirmed
- **Evidence:** `B17_walk_60fps` `ArmMax = 1970.4 °/s` vs `B17_walk_120fps` `ArmMax = 3940.8 °/s` (exact 2× because `MatchSimulation` advances at 60 Hz while 120 Hz renders alternate zero-dt and 1/60s steps). Note: `LiveRig.limit_speed` already handles `abs(dt) < 1e-6` correctly by reusing cached `lim_posed`. Once ANIM-001 removes the underlying 1970 °/s spike, 120 FPS peak angular velocity will drop proportionally.
