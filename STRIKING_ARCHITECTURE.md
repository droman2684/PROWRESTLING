# 3D Striking Mechanics & Biomechanical Animation Architecture

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Engine Stack:** Python 3.13, `pygame-ce 2.5.8`, `moderngl 5.13.0`, `numpy`  
**3D Rig Format:** 24-bone Mixamo skeletal meshes (`build/live/<legend>.npz`: `hogan`, `bret`, `owen`, `warrior`, `perfect`, `dibiase`)

---

## 1. Executive Summary & Approach Selection

Before this overhaul, 3D live strikes were computed by ad-hoc procedural offsets in `src/render3d/strikes.py` paired with unconstrained two-bone IK in `src/render3d/live_rig.py`. Quantitative baseline capture revealed severe defects:

- **152°–156° single-frame forearm flips** and **0.1° elbow collapse** on hooks (`hook_step2`).
- **9.3–11.9 in support-foot sliding** on punches (`jab`, `cross`).
- **3.05 in vertical floating** and backward arm-wing flailing on kicks (`front_kick`).
- **Severe hitbox desynchronization**: the legacy kick hit window triggered at `u=0.22` when the boot was still **58.04 in** from the opponent.

After evaluating pure keyframe clips, pure procedural physics, motion-capture retargeting, and hybrid architectures, we selected a **Hybrid Authored-Keyframe + Constrained Procedural IK Architecture**:

1. **Authored Biomechanical Keyframe Tracks (`StrikeKeyframe` / `StrikeDef`)**: Every move authors full-body ground-up coordination across 6–7 key phases (`Stance -> Anticipation -> Mid-Execution -> Contact -> Follow-Through -> Recovery -> Guard`) using bounded easing curves (`ease_out`, `smooth`, `snap`, `recoil`, `linear`).
2. **Constrained Procedural Targeting & 2-Bone IK (`LiveRig._chain_ik`, `LiveRig._leg_ik`)**: Strike end-effectors (knuckles, forearm, sole, instep, knee) dynamically aim toward the opponent's true 3D height and distance while enforcing anatomical elbow (`34°..166°`) and knee (`32°..170°`) bounds, singularity-safe elbow/knee pole vectors, and ribcage-cylinder torso clearance.
3. **Support-Foot-Aware Grounding & Crossfade Blending (`LiveRig.skin_mats`, `footwork.fade_hands`, `footwork.fade_feet`)**: Planted support feet lock to their world coordinates (`0.00 in` XY slide), vertical grounding derives from the planted support boot rather than the raised kicking leg, and both hands and feet crossfade cleanly across state transitions.
4. **Synchronized State Machine & Swept Hit Detection (`strike_combat.py`)**: A single data-driven `StrikeDef` drives visual animation timing, active hit windows, range/facing/height validation, duplicate-hit prevention, hit-stop, stamina cost, and matched opponent hit reactions.

---

## 2. System Architecture Diagram

```mermaid
flowchart TD
    IN["Player / AI Input (prototype.py)"] --> SM["StrikeStateMachine & Input Buffer (strike_combat.py)"]
    SM -->|"move_id, strike_u, whiff"| LIB["Data-Driven Strike Library: 18 Moves (strike_library.py)"]
    LIB -->|"evaluate_strike()"| POSE["Full-Body Figure Pose + Hand/Foot IK Targets"]
    POSE --> BLEND["Transition Crossfade: fade_feet & fade_hands (footwork.py)"]
    BLEND --> RIG["LiveRig 2-Bone Constrained IK & Support Grounding (live_rig.py)"]
    RIG -->|"skin_mats (24 bones)"| REND["ModernGL 3D Renderer (renderer.py)"]
    RIG -->|"Active Bone World Positions"| HIT["Swept Limb Collision vs Hurtbox3D (strike_combat.py)"]
    LIB -->|"active_window, range, height, damage"| HIT
    HIT -->|"Hit / Block / Miss Outcome"| REACT["Matched Opponent Reaction: 9 Profiles (strike_library.py)"]
    REACT --> RIG
    IN -->|"Live Match Sync"| BRIDGE["SIM3D Bridge (sim_bridge.py)"]
    BRIDGE --> LIB
```

---

## 3. Core Modules & Responsibilities

### 3.1 `src/render3d/strike_library.py` (Data-Driven Move Library & Pose Evaluator)
- **`StrikeDef`**: Reusable dataclass defining every gameplay and visual parameter for a strike:
  - Identity & classification (`move_id`, `display_name`, `category`, `classification`, `limb`, `starting_stance`)
  - 60 FPS reference frame timings (`anticipation_frames`, `execution_frames`, `followthrough_frames`, `recovery_frames`, `contact_frame`, `active_window_frames`, `whiff_extra_frames`)
  - Combat rules (`damage`, `stamina_cost`, `effective_range_in`, `min_range_in`, `target_height`, `target_height_in`, `forward_displacement_in`, `max_facing_angle_deg`, `hitbox_radius_in`)
  - Presentation & feel (`hit_reaction`, `reaction_dir`, `block_reaction`, `miss_reaction`, `sfx_event`, `hit_stop_frames`, `camera_shake_in`, `cancel_window_u`, `heavy`, `knockdown_on_counter`, `hand_fist`)
  - Authored `phases: Tuple[StrikeKeyframe, ...]`
- **`StrikeKeyframe`**: Captures full-body biomechanics at normalized time `u ∈ [0, 1]`:
  - Center-of-mass shift (`com_dx`, `com_dy`, `com_dz`) scaled by `rig_height / 74.0`
  - Kinetic chain rotations (`pelvis_yaw`, `chest_yaw`, `torso_lean`, `torso_roll`, `head_pitch`) creating authentic hip-before-shoulder X-factor separation
  - Footwork (`support_pivot`, `rear_pivot`, `lead_step_x/y/z`)
  - Scapular protraction (`sh_protract_l`, `sh_protract_r`)
  - Coordinated arms (`hand_l`, `hand_r`, `arc_l`, `arc_r`, `aim_l`, `aim_r`, `pole_l`, `pole_r`)
  - Kicking leg (`kick_active`, `kick_ank`, `kick_arc`, `kick_aim`, `kick_pole`, `kick_toe`)
- **`evaluate_strike()`**: Evaluates the full-body ground-up kinetic chain at any frame-rate-independent `u`:
  1. Scales COM displacement to character height and pivots all torso/hip rotations about the *moved* pelvis (eliminating unintended lever-arm translation).
  2. Applies progressive spine twist (`pelvis_yaw -> belly 45% -> chest_yaw`) plus forward lean and lateral roll counterbalance.
  3. Applies clavicle/shoulder protraction along the rotated chest forward vector.
  4. Solves coordinated arm targets with fist-offset back-off (`FIST_OFFSET_IN = 3.2 in`), honest reach clamping (`24.8 in * sc`), and chest-oriented elbow pole hints.
  5. Solves grounded bilateral footwork (lead step-in + rear heel pivot around planted toe) or single-leg kick kinematics (pinned support boot pivoting on ball + smooth hip-relative chamber/extension/re-chamber with continuous knee pole).
  6. Adds subtle whiff forward carry-through (`whiff > 0.0`) when heavy strikes miss.
- **`evaluate_hit_reaction()`**: Nine distinct opponent impact reactions (`head_light`, `head_medium`, `head_heavy`, `head_snap_up`, `body_fold`, `chest_chop`, `low_buck`, `club_crunch`, `guard_light`/`guard_heavy`) with grounded feet and realistic limb recoil.

### 3.2 `src/render3d/live_rig.py` (Constrained 2-Bone IK & Grounding)
- **Constrained Arm IK (`_chain_ik`)**:
  - Accepts `(wrist_xyz, elbow_pole_xyz)` tuples while remaining backward compatible with raw `(x, y, z)` targets.
  - Enforces anatomical elbow limits: `max_reach = (l1 + l2) * 0.972` (~166°, no lock/hyperextension) and `min_reach` at `34°` (eliminating the baseline 0.1° collapse and 152° flip).
  - Singularity-safe pole orthogonalization smoothly blends toward an anatomical downward-outward fallback whenever the raw pole approaches the shoulder-to-wrist axis.
  - **Torso-Cylinder Clearance**: Projects the solved elbow against the `Spine1 -> Spine2` segment and deflects the pole outward if `dist < 0.095 * height`, preventing arms from clipping through the ribcage.
- **Constrained Leg IK (`_leg_ik`)**:
  - Enforces anatomical knee bounds (`32°..170°`) and continuous pole hints so kicking knees never flip backward or hyperextend.
- **Support-Foot-Aware Grounding (`skin_mats`, `_foot_sub`)**:
  - Precomputes dense boot vertex subsets (`self._foot_sub["L"]`, `self._foot_sub["R"]`) at rig load time.
  - During single-leg kicks, grounds the character using the lower (supporting) boot's vertices rather than the global mesh minimum, preventing vertical floating (`3.05 in -> 0.38 in` on `front_kick`) when the kicking leg sweeps.
- **Hand Pose Tracking (`model_hands`, `self.last_hands`)**: Tracks figure-space wrist positions so `footwork.fade_hands()` can crossfade smoothly across state boundaries.

### 3.3 `src/render3d/footwork.py` (Transition Blending)
- **`fade_hands()`** and extended **`remember_feet()`**: Mirror the existing `fade_feet()` world-space crossfade for wrists (0.09s ease when entering/exiting IK-driven strike states), eliminating frame-1 hand snaps when transitioning between locomotion, guard, strikes, and hit reactions.

### 3.4 `src/render3d/strike_combat.py` (State Machine & Hit Detection)
- **13-State Combat Graph (`COMBAT_STATES`, `VALID_TRANSITIONS`)**:
  `idle`, `fighting_stance`, `locomotion`, `strike_anticipation`, `strike_execution`, `active_contact`, `follow_through`, `recovery`, `blocking`, `hit_reaction`, `stagger`, `knockdown`, `return_to_neutral`.
- **Frame-Rate Independence**: All timers advance in seconds (`dt`), and `strike_u = strike_elapsed / active_strike.duration_s` ensures startup and contact frames stay locked regardless of 30/60/120 Hz tick rates (while missed strikes extend past `u = 1.0` to `whiff_duration_s` for punishable recovery).
- **Input Buffering (`INPUT_BUFFER_WINDOW_S = 0.16s`)**: Inputs pressed during an active swing are stored without mid-swing pose snaps and execute cleanly once `strike_u >= cancel_window_u` in `follow_through` or `recovery`.
- **Swept Limb Hit Detection (`evaluate_strike_contact`, `Hurtbox3D`)**:
  - Validates active window overlap `[u_prev..u_curr]` vs `active_u_window`, duplicate-hit set (`hit_targets`), facing cone (`max_facing_angle_deg`), honest range (`min_range_in..effective_range_in`), and standing vs grounded posture (`target_height == "ground"`).
  - Performs 5-sample swept segment-to-cylinder collision (`_segment_to_cylinder_dist`) between the active striking limb bone positions and the opponent's height-banded `Hurtbox3D`.
  - Produces distinct `hit`, `block` (reduced chip damage + guard reaction; `low` kicks bypass high guard), or `none`/`miss` outcomes.

### 3.5 Game Integration (`src/render3d/strikes.py`, `src/render3d/sim_bridge.py`, `src/prototype.py`)
- **`strikes.py`**: Backward-compatible façade delegating all live 3D strikes to `strike_library.py`, with deterministic per-legend wrestling kits (`_HEAVY_PUNCH_KIT`, `_KICK_KIT`) for all 6 live legends (`hogan`, `warrior`, `bret`, `owen`, `perfect`, `dibiase`).
- **`sim_bridge.py`**: Evaluates `SK.strike_pose()`, applies `FW.fade_hands()`, passes per-hand `fist` morph weights (`(0.0, 0.0)` for open-hand chops/slaps/knee-clinch), and drives opponent `hit` / `body_hit` states using `SK.hit_reaction_pose()` matched to the attacker's `live_strike_id`.
- **`prototype.py`**: Assigns `w.live_strike_id` in `trigger_punch()` and `trigger_kick()`, and synchronizes `strike_window_from_manifest()`, `strike_total_duration()`, and `get_strike_hitbox_spec()` directly from `STRIKE_LIBRARY[mid]` so visual contact and simulation hitboxes share one source of truth.

### 3.6 Dedicated Visual Testing Tool (`src/striking_lab.py` & `launch_striking_lab.bat`)
- Standalone interactive 3D inspection sandbox supporting all 18 strikes, 5 playback speeds (`0.10x`–`1.50x`), pause & single-frame stepping, 4 camera presets (`Front`, `Side`, `Rear`, `3/4 Broadcast`), skeletal bone/joint-axis/hitbox/hurtbox/foot-contact overlays, 4 opponent modes (`Stationary`, `Moving`, `Blocking`, `Grounded`), wrestler build cycling, spacing adjustment, and headless `--capture` screenshot export.
