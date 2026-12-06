# Empire Pro Wrestling — Reference-Matched Wrestling Punch Implementation Report

**Date:** 2026-12-04  
**Spec:** `Wrestling_Punch_Animation_Implementation.md`  
**Primary Move Updated:** `STRIKE_LIBRARY["straight_punch"]` (*Standard Wrestling Punch*) in `src/render3d/strike_library.py`

## 1. Architecture & Ownership Summary

- **Authored Data-Driven Keyframe Clip:** Defined as an 8-keyframe normalized-time (`u in [0..1]`) `StrikeDef` in `src/render3d/strike_library.py` (`850 ms` = `51 frames` @ 60 fps reference):
  - **Anticipation (`0–250 ms`, `u = 0.000..0.294`):** Deliberate rear-leg weight load (`com_dx=+2.1, com_dy=-2.0`), `-18°` pelvis / `-34°` chest coil, wide cocked right fist (`hand_r=(8.6, -3.2, -3.2)`) with clear negative space, lead left arm extended forward (`hand_l=(-2.6, 12.2, -0.8)`) for readable asymmetric silhouette.
  - **Strike Presentation (`250–367 ms`, `u = 0.294..0.431`):** Rear heel pivots (`rear_pivot=0.65->1.0`), hips lead chest (`X-factor`), right arm sweeps along a wide readable arc (`arc_r=(3.8, 0, 0.3)`).
  - **Virtual Contact (`367–417 ms`, `contact_frame=22`, `u = 0.431`):** Collision-safe virtual contact endpoint backed off outside the opponent mesh (`aim_r=0.90, arc_r=(1.4, -1.4, 0.5)`), synchronized with the existing single-dispatch `AttackRecord` hitbox & damage resolver.
  - **Theatrical Follow-Through (`417–600 ms`, `u = 0.490..0.706`):** Expressive cross-body arm sweep (`hand_r=(-7.2, 13.8, -3.0)`), continued trunk turn (`chest_yaw=+48°`, `pelvis_yaw=+32°`) and theatrical forward inclination (`torso_lean=+13.5°`) with an intermediate bridge key at `u=0.52`.
  - **Recovery (`600–850 ms`, `u = 0.706..1.000`):** Smooth trunk unwind, rear heel settle, and return to exact combat stance (`_kf_guard(1.00)`).
- **Single-Owner Pipeline:** `evaluate_strike()` owns torso/pelvis/feet/hand IK targets during the strike; `LiveRig._chain_ik` & `_leg_ik` enforce anatomical elbow (`34°–166°`) and knee (`32°–170°`) bounds; `combat_rules` / `strike_combat` remain sole authority for hit/block/miss outcomes and single-dispatch damage.

## 2. Before vs. After Validation Metrics

Reproduction command:
```powershell
.\.venv\Scripts\python.exe tools\punch_audit_lab.py --tag after --render
```

| Build | Metric | Baseline (450ms Boxing Cross) | After (850ms Theatrical Punch) | Status |
|---|---|---:|---:|---|
| **Hogan (79 in)** | Duration / Contact `u` | 450 ms / 0.444 | **850 ms / 0.431** | PASS |
| **Hogan (79 in)** | Lead Foot Drift Max | 0.00 cm | **0.00 cm** (target <= 2 cm) | PASS |
| **Hogan (79 in)** | Sole Penetration Max | 0.000 cm | **0.000 cm** (target <= 1 cm) | PASS |
| **Hogan (79 in)** | Elbow R Range / Knee Min | [42.1°, 152.8°] / 108° | **[46.2°, 140.3°] / 108.4°** | PASS |
| **Hogan (79 in)** | Neck Max (°/s) | 94.5 | **81.1** (-14%) | PASS |
| **Hogan (79 in)** | Theatrical Sweep X / Reach Y | 20.1 in / 34.9 in | **37.0 in / 47.7 in** (+84% sweep) | PASS |
| **Owen (70 in)** | Lead Drift / Sole Pen / Neck Max | 0.00 cm / 0.000 cm / 89.8°/s | **0.00 cm / 0.000 cm / 77.0°/s** | PASS |
| **Vader (77 in)** | Lead Drift / Sole Pen / Neck Max | 0.00 cm / 0.000 cm / 93.4°/s | **0.00 cm / 0.000 cm / 80.2°/s** | PASS |
| **30 / 60 / 120 FPS** | Sweep X (in) & Lead Drift (cm) | — | **36.9 / 37.0 / 37.1 in & 0.00 cm** | PASS |

- **Automated Regression Suites:**
  - `tests/test_striking_mechanics_gate.py`: **PASS (9/9)** — includes 420-strike stress test, duplicate-hit prevention, 30/60/120 Hz timing, hit-confirm buffering, block/parry, and multi-build limits.
  - `tests/test_p0_movement_realism_gate.py`: **PASS (10/10)**
  - `tests/test_human_movement_audit_gate.py`: **PASS (4/4)**
  - `tests/test_grappling_mechanics_gate.py`: **PASS (5/5)**

## 3. Visual Before/After Captures (5-Phase Contact Sheets)

- **Baseline:** `docs/punch_audit/captures/baseline/hogan_gameplay_3q_phases.png`, `hogan_side_phases.png`, `owen_gameplay_3q_phases.png`
- **After:** `docs/punch_audit/captures/after/hogan_gameplay_3q_phases.png`, `hogan_side_phases.png`, `owen_gameplay_3q_phases.png`

## 4. Tuning Without Touching Combat Code

All timing and pose parameters live in `STRIKE_LIBRARY["straight_punch"]` inside `src/render3d/strike_library.py` (lines 696–805):
- Adjust phase durations via `anticipation_frames`, `execution_frames`, `followthrough_frames`, `recovery_frames`, `contact_frame`, and `active_window_frames` (normalized automatically by `duration_s` and `contact_u`).
- Adjust silhouette amplitude via each `StrikeKeyframe`'s `chest_yaw`, `pelvis_yaw`, `torso_lean`, `hand_r`, `hand_l`, `arc_r`, and `aim_r`.
- Adjust cancel responsiveness via `cancel_window_u`.

## 5. Changed Files & Rollback

- **Modified:** `src/render3d/strike_library.py` (`STRAIGHT_PUNCH` definition only — zero changes to walking, controls, damage, or combat state machine).
- **Added:** `tools/punch_audit_lab.py`, `docs/punch_audit/`.
- **Rollback:** Revert the `"straight_punch"` entry in `src/render3d/strike_library.py` to its previous 27-frame `StrikeDef`.
