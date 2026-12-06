# Phase C — Actual Pose Pipeline, Bone Ownership & Transform Audit

**Scope:** Live 3D wrestler pipeline (`sim_bridge._live_item` -> `LiveRig.skin_mats` -> `LiveDrawer.draw`).  
**Gate C Status:** IN PROGRESS (Static trace complete; runtime isolation telemetry pending in Phase B/E).

## 1. Actual Frame Execution Flow

```text
Sim tick (60 Hz fixed dt in MatchSimulation)
  -> w.x, w.y, w.z, w.facing_angle, w.state, w.state_time, w.anim_dist
  -> sim_bridge.rig_sprite(w, cam) -> _rig_clip(w) -> _live_item(...)
       1. Velocity & facing smoothing:
          - FW.track_velocity(st, foot_used, dt)         [world XY velocity, exp smooth tau=0.08s]
          - FW.smooth_facing(st, facing3d, dt, turn_tau) [exp smooth toward sim facing]
       2. Base 19-joint figure-space pose selection (mutually exclusive priority):
          a) override["joints"] (paired grapples, pins, submissions, lockup)
          b) FW.locomotion(...) when clip in ("walk", "run") -> P.walk / P.run / FW.sidestep + FW.lock_feet
          c) _ring_pose(...) (turnbuckle, dive, corner_stun, stomp, drops)
          d) recovery.down_pose / getup_pose / stumble
          e) SK.block(...) when state == "block"
          f) _live_strike(...) when clip in ("punch", "kick", "hit", "body_hit") -> (joints, hands, feet)
          g) rig.clip_joints(clip, u, loop) [stance applies STANCE_UPRIGHT_DEG + guard_pose(0.85)]
       3. Procedural joint-space overlays (ALL mutate 19-joint figure-space XYZ):
          - alive.apply(joints, clip, _LIVE_T, ...)      [breathing, weight shift, hunch, guard bounce, fidgets, winded]
          - feel.live_recoil(who, joints, facing3d)      [upper-body recoil impulse on hit/block/dizzy/idle/walk]
       4. World-space joint crossfade:
          - FW.crossfade(st, mode, joints, foot_used, facing3d, _LIVE_T) [linear XYZ lerp in world space]
       5. Stance foot planting:
          - FW.plant_feet(...) when clip in PLANT_CLIPS and feet is None
       6. Rope crossing clearance (if rope_cross_active)
       7. Head / neck look-at spring:
          - headlook.update(who, _LIVE_SIM, clip, _LIVE_T, facing3d, foot, joints, _foot_of) -> (yaw, pitch)
            [SKIPPED when clip == "tie" or look overridden!]
       8. IK target crossfades:
          - FW.fade_feet(st, rig, joints, feet, ...)
          - FW.fade_hands(st, rig, joints, hands, ...)
       9. Retargeting, IK, Speed Limit & GPU Skinning (LiveRig.skin_mats):
          - bone_mats(joints, look, feet, hands):
              * Torso (Hips, Spine, Spine1, Spine2, Neck, Head): _frame(up, right) @ C
                - Neck: _look_rot(joints, 0.35*yaw, 0.35*pitch) @ Rd
                - Head: _look_rot(joints, 1.00*yaw, 1.00*pitch) @ Rd
              * Shoulders (LeftShoulder, RightShoulder): _rot_between(R1[:,1], sh - mid_sh) @ R1
              * Upper limbs (LeftArm/RightArm, LeftUpLeg/RightUpLeg):
                - Legs: _leg_ik() ALWAYS runs (AUTO_LEG_IK=True)
                - Arms: _chain_ik() ONLY runs if `hands` dict is non-None! Otherwise raw direction retarget!
              * Child limbs (ForeArm, Hand, Leg, Foot, ToeBase): _rot_between(follow[:,1], dirv) @ follow
          - limit_speed(posed, state, now, active=clip not in UNLIMITED_CLIPS) [3600 deg/s cap]
          - Anatomy scaling (feet, hands, head)
          - Grounding (shifts all skin matrices vertically by -zmin of boot/body vertices)
      10. Secondary motion & pop absorb:
          - FW.remember_feet(st, rig, foot_used, facing3d)
          - FW.hair_spring(...) for hair + left/right tassels
          - _absorb_pop(...)
      11. GPU Linear Blend Skinning (LiveDrawer.draw)
```

## 2. Bone Writer Matrix & Identified Ownership Conflicts

| Chain | State | Base Owner | Overlays / Secondary Writers | Final Writer | Conflicts / Hazards Identified |
|---|---|---|---|---|---|
| **Neck / Head** | Idle / Stance | `clip_joints("stance")` -> `TORSO["Neck"/"Head"]` | `alive.apply` (breathing lag on `head` vs `neck`, `neck_roll` fidget ±2.4 in, guard bounce), `headlook.update` (glances + opponent aim), `crossfade` | `LiveRig.bone_mats` (`_look_rot`) + `limit_speed` | **CONFLICT 1:** `alive.apply` shifts `head` relative to `neck` (breathing phase lag `lag - b`, `neck_roll` 19° lateral tilt) while `headlook` simultaneously rotates `Neck`/`Head` toward target.<br>**CONFLICT 2:** `headlook` is completely skipped on `clip == "tie"`, causing an instant 1-frame snap to/from `(0,0)` and leaving `head.yaw/pitch/t` stale. |
| **Neck / Head** | Hit / Body Hit | `_live_strike` -> `SK.hit_reaction_pose` | `alive.apply` (`kb=0.4, kh=0.3`), `feel.live_recoil` (`neck=0.85, head=1.0`), `headlook.update` (impulse `vy += ±9, vp += ±10 rad/s`), `crossfade` | `LiveRig.bone_mats` (`_look_rot`) + `limit_speed` | **CONFLICT 3 (CRITICAL):** **Three competing hit-snap writers** stack on the neck/head simultaneously (`hit_reaction_pose` + `live_recoil` + `headlook` impulse). Also `headlook` uses `id(w) + int(t*10)` parity for snap direction, which can oppose the authored hit reaction! |
| **Neck / Head** | Walk / Run / Punch | `P.walk` / `P.run` / `SK.strike_pose` | `alive.apply`, `crossfade`, `headlook.update` | `LiveRig.bone_mats` (`_look_rot`) | **CONFLICT 4:** `headlook` uses `chest = atan2(shR.y - shL.y, shR.x - shL.x)` and clamps `yaw` to ±70° / `pitch` to [-45°, +25°]. At close range (`horiz` small), `atan2` flips rapidly; during punches, torso twist rapidly shifts `chest`, driving spring oscillation. |
| **Arms** | Idle / Stance | `clip_joints("stance")` + `guard_pose(0.85)` | `alive.apply` (breathing + guard bob + `shake_arms` 5.4 Hz sin + `point`/`wipe_face`), `crossfade` | `LiveRig.bone_mats` (direction-only, **no arm IK**) | **CONFLICT 5:** `shake_arms` fidget oscillates `haL/haR` Z at `34 rad/s` (5.4 Hz) without preserving forearm length. `guard_pose` hardcodes target XYZ relative to `head` and `sh` without arm-length constraints. |
| **Arms** | Walk / Backpedal / Sidestep | `P.walk` / `P.run` / `FW.sidestep` | `FW.locomotion` (lerps toward staggered `stance` by `amp` & `guard`, adds raw XYZ offsets in backpedal/sidestep), `alive.apply`, `crossfade` | `LiveRig.bone_mats` (direction-only, **no arm IK**) | **CONFLICT 6:** In `locomotion`, `amp` is floored at `0.90` even at 7 in/s crawl; `j = base + (walkj - base) * amp` injects asymmetric stance guard & extrapolates when `amp > 1.0`. Backpedal & sidestep add raw XYZ offsets to `el`/`ha`, distorting upper-arm/forearm directions and causing exaggerated arm flail/swing. |
| **Arms** | Punch / Kick / Transitions | `SK.strike_pose` (with `hands` IK) | `alive.apply` (on `hit`), `crossfade` (world XYZ lerp), `fade_hands` (world XYZ lerp) | `LiveRig._chain_ik` + `bone_mats` | **CONFLICT 7:** Entering/exiting strikes mixes `crossfade` (lerping `sh/el/ha` XYZ in world space) with `fade_hands` (lerping wrist IK target in world space, using `el - sh` from crossfaded joints as pole when `pole_fig` is None). |
| **Legs / Pelvis** | Walk / Backpedal / Sidestep | `P.walk` / `P.run` / `FW.sidestep` | `FW.lock_feet`, `FW.crossfade`, `FW.fade_feet` | `LiveRig._leg_ik` + `skin_mats` grounding | **CONFLICT 8:** `locomotion` blends `walkj` with staggered `stance` (`amp = max(0.90, min(1.08, speed/54.5))`), distorting stride symmetry & pelvis height. `lock_feet` pins XY in world space using `CONTACT_IN = 1.0 in`, but `skin_mats(..., ground=True)` shifts the whole skeleton vertically by `-zmin` AFTER IK, and `lock_feet` does not clamp max ankle-to-hip stretch before IK saturates! |
| **Full Body** | Fall / Down / Getup | `recovery.down_pose` / `getup_pose` / `clip_joints` | `alive.apply`, `crossfade`, `_mat_bounce` | `LiveRig.bone_mats` + `skin_mats` grounding | Grounding switches between dense boot vertices and sparse whole-body subsample at `hips_z > 22.0 and (head_z - hips_z) > 12.0`. |

## 3. Transform Space & Timing Audit Notes

- **Handedness & Rest Pose:** Live rigs are exported facing `-Y` in rest pose (`LeftArm` at `+X`, `RightArm` at `-X`); `bone_mats` maps figure space (`+Y` forward, `+X` right, `+Z` up) via `_frame(up, right)` and `_rot_between`. All rotation matrices are orthonormal 3×3; quaternions in `_limit_rot` use shortest-path dot-product sign check.
- **Timing Sources:**
  - Simulation uses fixed `1/60` s (`sim_core.py`).
  - `_live_item` computes `dt = max(0.0, min(0.1, _LIVE_T - st.t))` where `_LIVE_T` is the sim clock.
  - **Timing Defect Found:** `sim_bridge.py:1586` (running clothesline) passes hardcoded `1.0 / 60.0` to `FW.locomotion` instead of actual `dt`!
  - **Timing Defect Found:** `feel.py:260` (`_head_lag`) and `feel.py:205/236` hardcode `/ 60.0` tick conversion (coupled to 60 Hz sim ticks, which is consistent with `sim.clock.tick` but must be verified under 30/60/120 FPS render rates).
  - **Timing Defect Found:** `headlook.py:134-139` uses 2-step explicit symplectic Euler integration (`for _ in range(2): h = dt * 0.5`). With `OMEGA = 9.0` and `dt <= 0.1` (`h <= 0.05`), `OMEGA * h = 0.45`, which is stable, **but** at `dt = 0.0` (duplicate redraws), `head.vy`/`head.vp` are preserved while `hit` state check still runs.
  - **Non-deterministic/Time-aliased impulse:** `headlook.py:129` computes `side = 1.0 if (id(w) + int(t * 10)) % 2 else -1.0` — depends on Python memory address `id(w)` and wall/sim time modulo 0.1s!
