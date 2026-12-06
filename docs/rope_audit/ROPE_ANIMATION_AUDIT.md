# Rope-Run, Rope-Brace & Rope-Rebound Animation Audit

**Date:** 2026-12-04  
**Diagnostic Tool:** `tools/rope_audit_lab.py`  
**Before Capture:** `docs/rope_audit/rope_baseline_sheet.png`  
**After Capture:** `docs/rope_audit/rope_after_sheet.png`

## 1. Confirmed Baseline Defects

1. **Inverted Double-Bounce & 3,600 °/s Naruto Arm Whip in `_rope_bounce()` (`src/render3d/sim_bridge.py:2330`):**
   - After `rope_brace` finished compressing back (`-22°`) and drove forward (`+24°`) into `rope_rebound`, `_rope_bounce()` immediately pitched the upper body **backward `-24°` a second time** (`rebound_min_lean_deg = -2.2°`) and linearly yanked both elbows/hands behind the back (`haY = -14.6 in`), hitting the **3,600 °/s** joint limiter (`arm_deg_s_p95 = 3,409.3 °/s`).
2. **Forward-Reaching Zombie Arms & T-Pose in `rope_brace` (`src/render3d/sim_bridge.py:2103`):**
   - `arm_spread = 58 + 28*comp` pitched both arms **forward into empty air** (`haY = +15.1 in`) instead of back and wide onto the top rope behind the wrestler's shoulders, while hyper-flexing the knees (`50–62°`).

## 2. Fixes Implemented

- **`rope_brace` (`sim_bridge.py`):** Replaced forward arm pitch with a genuine pro-wrestling rope hit — wide athletic foot plant (`legs 18–28° / 34–48°`), back compression (`-18°`) with arms reaching **wide and back (`-24°` pitch, `50°` abduction)** toward the top rope, transitioning via smoothstep `drive` into an explosive `+20°` forward sprint launch with counter-phased sprint arms.
- **`_rope_bounce()` (`sim_bridge.py`):** Removed the inverted backward pitch and raw-XYZ arm override, replacing it with a clean decaying `+8°` forward acceleration lean (`0.18 s`) that hands off seamlessly into the Meshy `Running` sprint.

## 3. Before vs. After Metrics

| Metric | Baseline | After | Delta |
|---|---:|---:|---:|
| Arm Angular Speed P95 (°/s) | 3,409.3 | **960.4** | **-72%** |
| Arm Angular Speed Max (°/s) | 3,600.0 | **1,248.6** | **-65%** |
| Neck Angular Speed P95 / Max (°/s) | 171.0 / 361.2 | **154.5 / 299.6** | **-10% / -17%** |
| Rebound Min Forward Lean (°) | -2.2° (double-bounce) | **+20.3°** (continuous forward launch) | **Fixed** |
