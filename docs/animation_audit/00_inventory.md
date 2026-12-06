# Phase A — Repository, Engine, Rig & Asset Inventory

**Date:** 2026-12-04  
**Repository:** `D:\FrontPageSportsProWrestling`  
**Git HEAD:** `1bf70790f166038aa65de6f64c186aedf990e8cc` (with uncommitted local work preserved untouched)  
**Gate A Status:** PASS

## 1. Engine, Language & Runtime Stack

| Component | Version / Details |
|---|---|
| Language / Runtime | Python 3.13.13 (`.venv\Scripts\python.exe`) |
| Windowing / Input / Audio | `pygame-ce==2.5.8` (SDL 2.32.10) |
| 3D Renderer | Custom OpenGL 3.3 Core renderer via `moderngl==5.13.0` (GPU linear-blend skinning, 32-bone limit, shadow mapping, cel/rim/outline shaders) |
| Math / Array Backend | `numpy>=2.0` |
| Target Platform | Windows (x64), launched via `start.bat` -> `src/main.py` |
| Simulation Timestep | Fixed `FIXED_DT = 1.0 / 60.0` s (`src/sim_core.py:13`) with accumulator |
| World Units | Simulation in pixels (`PX_PER_IN` conversion in `src/sim_style.py`), 3D figure & arena space in **inches** (`+X` right, `+Y` forward, `+Z` up; ring mat height `RS.MAT_H`). |

## 2. Core Subsystem Paths

| Subsystem | Primary File(s) |
|---|---|
| Entry points | `src/main.py`, `src/play3d.py`, `src/striking_lab.py`, `src/grappling_lab.py` |
| Simulation & Input / AI | `src/sim_core.py`, `src/sim_style.py`, `src/ai_brain.py`, `src/combat_rules.py`, `src/sim_grapple.py`, `src/env_collision.py` |
| 3D Pose Bridge & State Routing | `src/render3d/sim_bridge.py` (`_live_item`, `_live_strike`, `_rig_clip`, `rig_sprite`, `rig_pair_sprites`) |
| Procedural Pose Library | `src/render3d/poses.py`, `src/render3d/move_poses.py`, `src/render3d/choreo.py` |
| Locomotion, Foot Planting & Crossfade | `src/render3d/footwork.py` (`locomotion`, `sidestep`, `lock_feet`, `plant_feet`, `crossfade`, `fade_feet`, `fade_hands`, `hair_spring`) |
| Life / Breathing / Idle Fidgets | `src/render3d/alive.py` (`apply`, `fidget`) |
| Head / Neck Tracking | `src/render3d/headlook.py` (`target_point`, `update`) |
| Impact Feel & Recoil | `src/render3d/feel.py` (`update`, `live_recoil`, `post`, `_head_lag`) |
| Per-Wrestler Motion Style | `src/render3d/style.py` (`STYLES`, `DEFAULT`) |
| Strikes & Hit Reactions | `src/render3d/strikes.py`, `src/render3d/strike_library.py`, `src/render3d/strike_combat.py` |
| Paired Grapples & Submissions | `src/render3d/grapple_library.py` |
| Mat Recovery & Get-Up | `src/render3d/recovery.py` |
| Live Skeletal Retargeting, IK & GPU Skinning | `src/render3d/live_rig.py` (`LiveRig`, `bone_mats`, `_leg_ik`, `_chain_ik`, `limit_speed`, `skin_mats`, `LiveDrawer`) |
| Legacy 52-Bone Rig Solver | `src/render3d/rig_solver.py` (used by MakeHuman/legacy actors, not `LiveRig`) |
| Renderer & Camera | `src/render3d/renderer.py`, `src/render3d/camera.py`, `src/render3d/ropes.py`, `src/render3d/rope_clearance.py` |

## 3. Live Skeletal Rig Inventory (`build/live/*.npz`)

- **Total live rigs:** 28 `.npz` character rigs + corresponding `*_tex0.png` textures and `build/sprites/*_poses.json` clip files.
- **Shared skeleton:** All 28 rigs share an identical **24-bone Mixamo-derived hierarchy** with 0 hierarchy deviations:
  - Root/Spine/Head: `Hips` (0) -> `Spine` (1) -> `Spine1` (2) -> `Spine2` (3) -> `Neck` (4) -> `Head` (5) -> `HeadTop_End` (6), `headfront` (7)
  - Left Arm: `Spine2` -> `LeftShoulder` (8) -> `LeftArm` (9) -> `LeftForeArm` (10) -> `LeftHand` (11)
  - Right Arm: `Spine2` -> `RightShoulder` (12) -> `RightArm` (13) -> `RightForeArm` (14) -> `RightHand` (15)
  - Left Leg: `Hips` -> `LeftUpLeg` (16) -> `LeftLeg` (17) -> `LeftFoot` (18) -> `LeftToeBase` (19)
  - Right Leg: `Hips` -> `RightUpLeg` (20) -> `RightLeg` (21) -> `RightFoot` (22) -> `RightToeBase` (23)
- **Twist bones / Fingers / Hair bones:** None. Closed fists are implemented via GPU rest-space vertex morph (`_fist_morph` + `u_fist`). Hanging hair/tassels are implemented via vertex mask + world-space spring offset (`u_dangle`).
- **Rest pose convention:** Rest mesh faces **`-Y`** (`headfront` at `y = -6.12`, `LeftToeBase` at `y = -3.43`, `LeftArm` at `x = +9.96`, `RightArm` at `x = -10.32`). `arm_world` is a uniform positive scale (`0.378`–`0.465`) plus minor XY translation.
- **Skin weights:** 4 influences per vertex (`bi`, `bw`); verified `sum(bw) == 1.000` (min `1.000`, max `1.000`) across all tested rigs.
- **Representative body proportions (inches):**

| Wrestler | Verts | Height (in) | UpArm | ForeArm | Thigh | Shin | Neck->Head |
|---|---:|---:|---:|---:|---:|---:|---:|
| `owen` (cruiser/tech) | 31,377 | 70.00 | 9.46 | 9.27 | 14.95 | 14.85 | 5.18 |
| `bret` (technician) | 31,101 | 72.00 | 9.81 | 9.88 | 15.42 | 16.68 | 5.61 |
| `hbk` (agile) | 31,320 | 73.00 | 10.21 | 10.11 | 15.69 | 16.55 | 5.14 |
| `macho` (medium) | 31,296 | 74.00 | 9.93 | 10.16 | 15.75 | 15.67 | 5.09 |
| `hogan` (heavyweight) | 31,290 | 79.00 | 10.46 | 9.88 | 17.37 | 16.88 | 6.13 |
| `undertaker` (tall) | 31,056 | 82.00 | 11.25 | 12.79 | 17.30 | 17.76 | 5.87 |
| `vader` (super-heavy) | 31,155 | 77.00 | 11.00 | 10.39 | 16.26 | 16.67 | 4.39 |
| `bundy` (super-heavy) | 31,257 | 77.00 | 10.93 | 10.79 | 15.76 | 17.28 | 4.50 |

## 4. Animation Sources

1. **Baked 19-joint figure-space JSON clips (`build/sprites/<legend>_poses.json`):** 19 clips (`stance`, `walk`, `run`, `punch`, `kick`, `big_boot`, `hit`, `body_hit`, `fall`, `down`, `getup`, `cover`, `taunt`, `tie`, `elbow_drop`, `mv-body-slam-atk/vic`, `mv-vertical-suplex-atk/vic`), 1–24 frames each, linearly interpolated in figure-space XYZ (`LiveRig._clip_joints`).
2. **Procedural 19-joint pose generators:**
   - `poses.py`: `walk`, `run`, `hurt_walk`, `wrestling_stance`, `side_shuffle`, `getup`, `sell_down`, etc.
   - `footwork.py`: `locomotion`, `sidestep` (procedural shuffle), `lock_feet`, `plant_feet`, `crossfade`, `fade_feet`, `fade_hands`.
   - `strike_library.py` / `strikes.py`: 23 strikes + 9 matched hit reactions.
   - `grapple_library.py`: 12 paired throws + 4 submissions + lock-up.
   - `recovery.py`: mat sell, staged get-up, post-getup stumble.
3. **Runtime procedural overlays:**
   - `alive.py`: breathing, weight shift, fatigue hunch, guard bounce, idle fidgets (`shake_arms`, `neck_roll`, `point`, `wipe_face`), winded bend.
   - `feel.py`: `live_recoil` (upper-body impact snap).
   - `headlook.py`: damped-spring `(yaw, pitch)` head/neck aim + hit-impulse snap.

## 5. Pre-Audit Baseline Test Results

Executed prior to any code modifications:
- `.venv\Scripts\python.exe tests\test_p0_movement_realism_gate.py`: **PASS** (10/10 gates)
- `.venv\Scripts\python.exe tests\test_striking_mechanics_gate.py`: **PASS** (9/9 gates)
- `.venv\Scripts\python.exe tests\test_grappling_mechanics_gate.py`: **PASS** (5/5 gates)
