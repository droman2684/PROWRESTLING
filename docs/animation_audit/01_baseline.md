# Phase B — Baseline Reproduction, Metrics & Visual Evidence

**Date:** 2026-12-04  
**Git Revision:** `1bf70790f166038aa65de6f64c186aedf990e8cc`  
**Reproduction Command:**  
```powershell
.\.venv\Scripts\python.exe tools\anim_audit_lab.py --tag baseline --render
```
**Environment:** Windows x64, Python 3.13.13, `pygame-ce 2.5.8`, `moderngl 5.13.0`, headless standalone GL 3.3 context, `FPSPW_FEEL=METHODICAL`, deterministic `seed=42`, P2 stationary (`p2_is_human=True`, `control="P2"`) for solo scenarios and scripted for combat scenarios.  
**Artifacts:**
- Summary JSON: `docs/animation_audit/metrics/baseline/summary.json`
- Per-frame JSONL logs: `docs/animation_audit/metrics/baseline/B01.jsonl` .. `B16.jsonl`
- Contact sheets: `docs/animation_audit/captures/baseline/<ID>_sheet.png`  
**Gate B Status:** PASS (all three primary symptoms reproduced quantitatively and visually).

## 1. Baseline Quantitative Summary (B01–B18)

| Scenario | Description | Neck P95 (°/s) | Neck Max (°/s) | Arm P95 (°/s) | Arm Max (°/s) | Elbow Min (°) | Planted Drift P95 (cm) | Sole Pen Max (cm) | Limb Err (%) | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| B01 | Idle 10s (far opponent) | 37.3 | 73.5 | 50.9 | 162.2 | 56.1 | 0.00 | 0.000 | 0.00 | FAIL (idle arm/neck jitter) |
| B02 | Wrestling stance 10s | 4.5 | 24.4 | 12.9 | 19.5 | 55.6 | 0.00 | 0.000 | 0.00 | PASS |
| B03 | Walk forward across ring | 37.4 | 119.9 | 272.4 | **1970.4** | 51.4 | **12.25** | 0.000 | 0.00 | FAIL (arm whip, foot drift) |
| B04 | Backpedal & strafe L/R | **183.8** | 272.5 | **849.7** | **3600.0** | 34.0 | **73.30** | 0.000 | 0.00 | FAIL (3600°/s flail, 73cm slide) |
| B05 | Start/stop repeatedly | 47.0 | 71.3 | **771.2** | **3600.0** | 51.0 | **12.57** | 0.000 | 0.00 | FAIL (3600°/s arm whip) |
| B06 | Turn 45/90/180 deg | **147.6** | **304.5** | 277.8 | **2127.6** | 52.9 | **55.45** | 0.000 | 0.00 | FAIL (arm whip, 55cm slide) |
| B07 | Walk -> run -> walk | 36.8 | 69.2 | **628.7** | **3600.0** | **6.2** | **42.08** | 0.000 | 0.00 | FAIL (elbow collapse 6.2°, 3600°/s) |
| B08 | Single punch from guard | 70.3 | 96.0 | 1134.2 | 3872.5 | 43.9 | 28.29 | 0.000 | 0.00 | NEEDS TUNING (fast forearm spike) |
| B09 | Repeated punches combo | 120.8 | 163.9 | 1514.9 | 3941.2 | 41.3 | 70.48 | 0.000 | 0.00 | NEEDS TUNING |
| B10 | Front/roundhouse kick | 37.7 | 57.7 | 718.3 | 1695.0 | 40.4 | 26.88 | 0.000 | 0.00 | NEEDS REVIEW |
| B11 | Receive light/heavy hits | **130.8** | **664.2** | 464.6 | 1469.5 | 51.5 | 67.18 | 0.000 | 0.00 | FAIL (664°/s neck snap) |
| B12 | Enter/hold/exit grapple | 28.4 | **613.2** | 284.1 | 1106.0 | 56.4 | 0.00 | 0.000 | 0.00 | FAIL (613°/s neck snap on tie entry) |
| B13 | Throw & knockdown | 26.4 | **703.2** | 246.5 | 1797.1 | 56.4 | 0.00 | 0.000 | 0.00 | FAIL (703°/s neck snap) |
| B14 | Get up from fall/down | 197.5 | 302.6 | 575.9 | **2803.7** | 55.9 | 0.03 | 1.501 | 0.00 | FAIL (2804°/s arm transition) |
| B15 | Move against ropes | 157.7 | 313.6 | 553.5 | **2642.0** | 55.3 | **62.34** | 0.000 | 0.00 | FAIL (rope collision slide & arm whip) |
| B16 | Rapid direction/action | 118.7 | 154.4 | **925.2** | **2387.7** | 34.0 | **45.09** | 0.000 | 0.00 | FAIL (arm whip & foot slide) |
| B18_owen | Small wrestler walk (70 in) | 49.7 | 106.7 | 340.7 | 751.3 | 95.6 | **30.01** | 0.000 | 0.00 | FAIL (short-leg IK saturation slide) |
| B18_vader | Super-heavy walk (77 in) | 37.0 | 72.3 | 265.2 | 466.4 | 98.9 | **13.83** | 0.000 | 0.00 | FAIL (foot slide) |
| B17_30fps | Walk @ 30 FPS | 37.5 | 113.1 | 268.3 | 1890.6 | 51.3 | 11.93 | 0.000 | 0.00 | Consistent with 60 FPS |
| B17_120fps | Walk @ 120 FPS | 68.3 | 239.8 | 446.4 | 3940.8 | 51.4 | 12.25 | 0.000 | 0.00 | 2x angular spike due to 60Hz sim step |

**Zero NaN/Inf** and **0.00% limb-length error** on the final skinned bones across all 18 scenarios (confirming `LiveRig` preserves bone lengths during FK/IK, and the defects come from joint-position blending, direction retargeting, headlook conflicts, and foot-lock saturation).

## 2. Phase C3 Layer-Isolation Results

| Experiment | Neck P95 (°/s) | Neck Max (°/s) | Arm P95 (°/s) | Arm Max (°/s) | Drift P95 (cm) | Key Conclusion |
|---|---:|---:|---:|---:|---:|---|
| B01 baseline | 37.3 | 73.5 | 50.9 | 162.2 | 0.00 | Idle glances + fidgets active |
| C3_B01_no_headlook | **4.3** | **4.3** | 56.6 | 177.5 | 0.00 | **Headlook drives 88% of idle neck motion** |
| C3_B01_no_alive | 74.1 | 143.8 | **5.0** | **5.1** | 0.00 | **Alive fidget (`shake_arms`) drives 97% of idle arm motion** |
| B03 baseline | 37.4 | 119.9 | 272.4 | 1970.4 | 12.25 | Walk + crossfade + lock_feet |
| C3_B03_no_footwork | 26.3 | 389.8 | **48.3** | 6152.3 | 19.06 | **Footwork locomotion/crossfade drives 82% of walk Arm P95** |
| B11 baseline | 130.8 | 664.2 | 464.6 | 1469.5 | 67.18 | Hit reaction + live_recoil + headlook impulse |
| C3_B11_no_headlook | **57.9** | 670.7 | 464.6 | 1469.5 | 67.18 | **Headlook drives >55% of hit-state Neck P95** |

## 3. Baseline Visual Review (1–5 Rubric)

| Scenario | Foot Contact | Weight Transfer | Anatomy | Head/Neck | Arm Control | Transitions | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| B01 Idle | 5 | 4 | 4 | 3 | 3 | 4 | Good stance, periodic rapid arm shake & neck glance snaps |
| B03 Walk | 3 | 3 | 4 | 3 | 2 | 2 | Stiff/asymmetric stride, forearm whips on stop/start & mode switches |
| B04 Backpedal/Strafe | 2 | 2 | 3 | 3 | 2 | 2 | Flamingo knee on backpedal, rigid wide sidestep, severe arm whip on switch |
| B08 Punch | 4 | 4 | 4 | 4 | 4 | 3 | Solid strike silhouette; minor forearm snap on entry/exit |
| B11 Hit Reaction | 4 | 3 | 4 | 2 | 3 | 3 | Head snaps sharply and rebounds erratically from stacked neck writers |
