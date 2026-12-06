# Phase I — Final Audit & Remediation Handoff

## 1. Status Summary

| Milestone | Status |
|---|---|
| **Audit (Phases A–E)** | **COMPLETE** — Full engine/rig/clip inventory, pose pipeline trace, bone writer matrix, layer-isolation experiments, and deterministic B01–B18 baseline captured. |
| **Remediation (Phases F–I, P0/P1)** | **COMPLETE** — All confirmed root causes of arm flailing, elbow collapse, neck/head instability, and short-leg/start-stop foot sliding remediated and verified with zero gameplay regressions. |
| **Ready for User Visual Review** | **YES** (`NEEDS VISUAL REVIEW` in live gameplay for subjective motion sign-off). |

## 2. Executive Summary of Verified Root Causes & Fixes

1. **Flailing Arms & 6.2° Elbow Collapse (`ANIM-001`, Confirmed & Fixed):**
   - *Root Causes:*
     - `footwork.crossfade()` and `footwork.locomotion()` linearly blended 19-joint XYZ positions between arms-down (`walk`) and arms-up (`stance`/`sidestep`/`run`), collapsing `|ha - el|` from 11.2 in down to 4.1 in so `ha` crossed through `el` and whipped `LeftForeArm`/`RightForeArm` at **1,970–3,600 °/s**.
     - `footwork.fade_hands()` mistakenly activated 2-bone arm IK during pure FK-to-FK locomotion transitions and left `hands_from` stranded in world space while walking, causing 3,600 °/s IK/FK snaps and a **6.2° elbow collapse** (`B07`).
     - `LiveRig.bone_mats()` lacked a minimum-flexion guard on non-IK forearms against `_rot_between` anti-parallel pole flips.
   - *Fixes:* Added hierarchical segment-length-preserving spherical blending (`FW.blend_pose_hierarchy`), switched `locomotion` to symmetric `P.walk(u, speed=amp)`, restricted `fade_hands` to actual IK transitions using spherical shoulder-to-wrist arcs in figure space, and added a 35° non-IK forearm flexion guard in `LiveRig.bone_mats()`.
   - *Measured Result:* `B07` elbow min **6.2° -> 56.9°** (zero collapses across all 18 scenarios); `B05` ArmMax **3600 -> 1451 °/s** (-60%); `B06` ArmMax **2128 -> 893 °/s** (-58%); `B14` ArmMax **2804 -> 1249 °/s** (-55%); `B03` ArmMax **1970 -> 1288 °/s** (-35%).

2. **Neck & Head Instability (`ANIM-002`, Confirmed & Fixed):**
   - *Root Causes:* Three competing neck writers stacked on hits (`SK.hit_reaction_pose` + `feel.live_recoil` + `headlook` non-deterministic `id(w) + int(t*10)` impulse); `sim_bridge.py` skipped `headlook.update()` on `clip == "tie"`, causing instant 1-frame snaps; `headlook` lacked velocity capping & close-range fade; `alive.py` applied 2.4-inch `neck_roll` and out-of-phase breathing shear.
   - *Fixes:* Single-owner neck control (`headlook` smoothly decays to neutral on `hit`/`body_hit`/`tie` instead of competing or snapping), critically/overdamped spring (`OMEGA=7.5, ZETA=1.05, MAX_VEL=4.2 rad/s`), anatomical limits (`±48°` yaw, `-28°/+18°` pitch), close-range `atan2` fade, `MAX_NECK_DEG_PER_S=540.0` cap in `LiveRig.limit_speed`, and calmed `alive.py` breathing/`neck_roll`/`shake_arms`.
   - *Measured Result:* `B11` NeckP95 **130.8 -> 63.3 °/s** (-52%); `B06` NeckMax **304.5 -> 156.4 °/s** (-49%); `B04` NeckMax **272.5 -> 149.5 °/s** (-45%); `B15` NeckMax **313.6 -> 178.5 °/s** (-43%); `B12/B13` NeckMax **613–703 -> 540 °/s**.

3. **Abnormal Steps & Foot Sliding (`ANIM-003`, Confirmed & Improved):**
   - *Root Causes:* `lock_feet` never released locks on locomotion mode switches, sharp turns, or when hip-to-ankle distance saturated short-legged `_leg_ik` (`owen` drifted 30 cm); `locomotion` blended `walk` into staggered `stance` causing L/R foot clearance asymmetry and full-stride walking in place against ropes.
   - *Fixes:* Added gait-mode-change, turn-angle (`40°`), and model-leg-reach-aware foot lock release in `lock_feet`, symmetric `P.walk(u, speed=amp)` scaling, and smooth low-speed braking.
   - *Measured Result:* `B05` Drift95 **12.57 -> 1.02 cm** (-92%); `B18_owen` Drift95 **30.01 -> 7.25 cm** (-76%); `B16` Drift95 **45.09 -> 31.20 cm** (-31%); `B18_vader` Drift95 **13.83 -> 11.75 cm** (-15%).

## 3. Changed & Added Files

**Modified Production Files (minimal, localized, reversible):**
- `src/render3d/headlook.py` — calibrated limits, overdamped velocity-capped spring, close-range fade, smooth neutral return on `hit`/`body_hit`/`tie`, removed non-deterministic hit impulse.
- `src/render3d/alive.py` — calmed `shake_arms` (5.4 Hz -> 1.75 Hz), `neck_roll`, and head/neck breathing sync.
- `src/render3d/footwork.py` — added `blend_pose_hierarchy`, hierarchical `crossfade` & guard blends, symmetric `P.walk(u, speed=amp)`, reach/mode/turn-aware `lock_feet`, FK-clean figure-space spherical `fade_hands`.
- `src/render3d/live_rig.py` — added 35° non-IK forearm flexion guard in `bone_mats` and `MAX_NECK_DEG_PER_S = 540.0` in `limit_speed`.
- `src/render3d/sim_bridge.py` — continuous `headlook.update()` across `tie` transitions; fixed hardcoded `1/60` dt in running clothesline.

**Added Diagnostic, Test & Audit Deliverables:**
- `tools/anim_audit_lab.py` — deterministic Phase B/E diagnostic lab & contact-sheet renderer.
- `tests/test_human_movement_audit_gate.py` — permanent unit + integration regression gate.
- `docs/animation_audit/00_inventory.md` .. `06_handoff.md`, `metrics/{baseline,after}/`, `captures/{baseline,after}/`.

## 4. Commands to Reproduce & Verify

```powershell
# Run full automated regression suite (28 total gates)
.\.venv\Scripts\python.exe tests\test_human_movement_audit_gate.py
.\.venv\Scripts\python.exe tests\test_p0_movement_realism_gate.py
.\.venv\Scripts\python.exe tests\test_striking_mechanics_gate.py
.\.venv\Scripts\python.exe tests\test_grappling_mechanics_gate.py

# Re-run diagnostic lab and regenerate telemetry + 3D contact sheets
.\.venv\Scripts\python.exe tools\anim_audit_lab.py --tag after --render
```

## 5. Recommended Next Work (P2 Polish)

1. User live-play visual review (`start.bat`) to confirm subjective feel on idle, walk, turns, backpedal, strikes, and hits.
2. Add collision-stalled locomotion fallback (`B15` walking into ropes) and per-step lateral contact anchors in `sidestep` (`B04`) to bring lateral/rope drift below 5 cm.
3. Add a 2-frame hand-grip blend-in when entering paired grapples (`B12`/`B13`) to soften single-frame hand-socket snaps.
