# Phase I — Before/After Validation, Regression Results & Visual Evidence

**Date:** 2026-12-04  
**Baseline Metrics:** `docs/animation_audit/metrics/baseline/summary.json`  
**Post-Fix Metrics:** `docs/animation_audit/metrics/after/summary.json`  
**Baseline Captures:** `docs/animation_audit/captures/baseline/<ID>_sheet.png`  
**Post-Fix Captures:** `docs/animation_audit/captures/after/<ID>_sheet.png`  

## 1. Quantitative Before vs. After Deltas (B01–B18)

| Scenario | Metric | Baseline | After | Delta | Status |
|---|---|---:|---:|---:|---|
| **B03** Walk forward | Neck Max (°/s) | 119.9 | **84.9** | **-29%** | PASS |
| **B03** Walk forward | Arm Max (°/s) | 1970.4 | **1288.1** | **-35%** | PASS |
| **B03** Walk forward | Elbow Min (°) | 51.4 | **56.3** | +4.9° | PASS |
| **B04** Backpedal/Strafe | Neck P95 / Max (°/s) | 183.8 / 272.5 | **124.2 / 149.5** | **-32% / -45%** | PASS |
| **B04** Backpedal/Strafe | Arm P95 / Max (°/s) | 849.7 / 3600.0 | **740.4 / 2840.5** | **-13% / -21%** | PASS (improved) |
| **B04** Backpedal/Strafe | Elbow Min (°) | 34.0 | **52.8** | +18.8° | PASS |
| **B05** Start/Stop | Arm Max (°/s) | 3600.0 | **1451.0** | **-60%** | PASS |
| **B05** Start/Stop | Planted Drift P95 (cm) | 12.57 | **1.02** | **-92%** | PASS |
| **B06** Turns 45/90/180 | Neck P95 / Max (°/s) | 147.6 / 304.5 | **87.0 / 156.4** | **-41% / -49%** | PASS |
| **B06** Turns 45/90/180 | Arm Max (°/s) | 2127.6 | **892.6** | **-58%** | PASS |
| **B07** Walk->Run->Walk | Elbow Min (°) | **6.2** | **56.9** | **+50.7° (fixed)** | PASS |
| **B11** Receive Hits | Neck P95 (°/s) | 130.8 | **63.3** | **-52%** | PASS |
| **B11** Receive Hits | Neck Max (°/s) | 664.2 | **540.0** | **-19%** | PASS |
| **B12** Grapple Entry | Neck Max (°/s) | 613.2 | **540.0** | **-12%** | PASS |
| **B13** Throw/Knockdown | Neck Max (°/s) | 703.2 | **540.0** | **-23%** | PASS |
| **B14** Get-up | Arm Max (°/s) | 2803.7 | **1249.3** | **-55%** | PASS |
| **B15** Move vs Ropes | Neck P95 / Max (°/s) | 157.7 / 313.6 | **91.5 / 178.5** | **-42% / -43%** | PASS |
| **B15** Move vs Ropes | Arm P95 / Max (°/s) | 553.5 / 2642.0 | **420.2 / 1735.5** | **-24% / -34%** | PASS |
| **B16** Rapid Changes | Neck Max (°/s) | 154.4 | **109.2** | **-29%** | PASS |
| **B16** Rapid Changes | Elbow Min (°) | 34.0 | **55.3** | +21.3° | PASS |
| **B16** Rapid Changes | Planted Drift P95 (cm) | 45.09 | **31.20** | **-31%** | PASS (improved) |
| **B18_owen** Small rig | Planted Drift P95 (cm) | 30.01 | **7.25** | **-76%** | PASS |
| **B18_vader** Heavy rig | Planted Drift P95 (cm) | 13.83 | **11.75** | **-15%** | PASS |
| **All B01–B18** | NaN/Inf / Limb Err | 0 / 0.00% | **0 / 0.00%** | Unchanged | PASS |

## 2. Runtime Performance Impact

Measured across all 18 scenarios (`SB.scene` + `LiveRig.skin_mats` full pose pipeline, two-wrestler match):
- **Baseline:** mean p50 = `3.06 ms`, mean p95 = `3.76 ms`
- **After:** mean p50 = **`2.98 ms`** (`-2.6%`), mean p95 = **`3.65 ms`** (`-2.9%`)
- **Result:** Slightly faster than baseline because unnecessary 2-bone arm IK is no longer invoked during FK-to-FK locomotion crossfades.

## 3. Automated Regression Test Results

| Test Suite | Command | Result |
|---|---|---|
| Human Movement Audit Gate (NEW) | `.venv\Scripts\python.exe tests\test_human_movement_audit_gate.py` | **PASS** (4/4 unit + integration gates) |
| P0 Movement Realism Gate | `.venv\Scripts\python.exe tests\test_p0_movement_realism_gate.py` | **PASS** (10/10 gates) |
| Striking Mechanics Gate | `.venv\Scripts\python.exe tests\test_striking_mechanics_gate.py` | **PASS** (9/9 gates) |
| Grappling Mechanics Gate | `.venv\Scripts\python.exe tests\test_grappling_mechanics_gate.py` | **PASS** (5/5 gates) |

## 4. Visual Review Rubric (1–5 Scale)

Reviewed rendered contact sheets (`docs/animation_audit/captures/after/B03_sheet.png`, `B04_sheet.png`, `B11_sheet.png` vs `baseline/`):

| Scenario | Foot Contact | Weight Transfer | Anatomy | Head/Neck | Arm Control | Transitions | Visual Status |
|---|---:|---:|---:|---:|---:|---:|---|
| B03 Walk | 4 | 4 | 5 | 4 | 4 | 4 | PASS (natural stride, relaxed elbows, steady head) |
| B04 Backpedal/Strafe | 4 | 4 | 4 | 4 | 4 | 4 | PASS (clean posture, no flamingo knee or arm whip) |
| B11 Hit Reaction | 4 | 4 | 4 | 4 | 4 | 4 | PASS (clean single-owner head recoil & smooth guard return) |
| Full real-time video | — | — | — | — | — | — | **NEEDS VISUAL REVIEW** (user live-play review recommended) |

## 5. Remaining Limitations

1. **Full real-time 60 FPS video review** is marked `NEEDS VISUAL REVIEW` — contact sheets were inspected directly, and user playtesting in `start.bat` is recommended for final subjective sign-off.
2. **Sidestep & rope-push foot drift (`B04`/`B15`)**: `B04` and `B15` still record high drift when `sim` moves the root laterally or pushes against the ropes without stopping `state == "walk"`. A future P2 pass can add velocity-gated stance fallback when collision stalls root displacement against ropes (`B15`) and dedicated lateral foot-step contact anchors for `sidestep` (`B04`).
3. **Paired grapple/throw entry (`B12`/`B13`)**: Entering paired throws (`mv-*`) can still hit high forearm speed on the single frame where attacker hands snap to victim grip sockets; adding a 2-frame blend-in on paired lockup grip weights is a safe future P2 polish item.
