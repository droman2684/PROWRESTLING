# 3D Paired Grappling & Submission Biomechanical Architecture

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Module:** [`src/render3d/grapple_library.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/grapple_library.py)  
**Interactive Inspection Tool:** [`src/grappling_lab.py`](file:///D:/FrontPageSportsProWrestling/src/grappling_lab.py) ([`launch_grappling_lab.bat`](file:///D:/FrontPageSportsProWrestling/launch_grappling_lab.bat))

---

## 1. Root Causes Resolved from Legacy `choreo.py`

Quantitative baseline capture ([`screenshots/grappling_baseline/baseline_grapple_metrics.json`](file:///D:/FrontPageSportsProWrestling/screenshots/grappling_baseline/baseline_grapple_metrics.json)) and frame-by-frame inspection revealed five systemic defects in the legacy live 3D grappling pipeline:

1. **Floating Victim Legs on Standing Bent Setups**: Rotating the entire victim skeleton about its pelvis (`vrot = (50°..80°, 0, 180)`) lifted straight legs 2–3 feet into mid-air during `VERTICAL SUPLEX`, `DDT`, `POWERBOMB`, and `PILEDRIVER` setups.
2. **Zero Hand/Foot IK Sent to `LiveRig`**: `sim_bridge.rig_pair_sprites()` passed `override={"joints": act.joints}` with `hands=None, feet=None`. Because Mixamo limbs are 15–25% shorter than `poses.py` stick figures, average hand-to-target grip error reached **`11.7–17.6 in`** (peaks up to **`24.6 in`** on height mismatches).
3. **Scale-Blind Pairing**: `choreo.actors()` received dummy `Look()` scale `1.0` regardless of actual character height (`owen` 70" vs. `hogan` 79").
4. **Discontinuous 1-Frame Grip Teleportation**: `choreo.py:181` switched `grip` abruptly at `k > 0.5`.
5. **Mat Hovering & Sinking**: Hardcoded stick-figure joint radii caused victims to hover `+5.6–16.2 in` at impact and caused attackers on `DDT` to sink `-5.48 in` beneath the canvas.

---

## 2. Redesigned Dual-Character Biomechanical Architecture

```mermaid
flowchart TD
    SIM["SIM3D Interaction: Lock-Up / Throw / Submission (sim_bridge.py)"] --> RES["match_grapple_id() / evaluate_grapple_pair() (grapple_library.py)"]
    RES --> VIC["1. Pose Victim First (Height-Scaled + Planted Feet if Standing)"]
    VIC --> FLUSHV["2. Exact Skinned-Mesh Mat Clamp (_mesh_min_z_world) + Damped Bounce"]
    FLUSHV --> SOCK["3. Extract Real 3D Skinned Victim Surface Sockets (13 Grip Types)"]
    SOCK --> BLEND["4. Continuous Grip Blending (grip_a -> grip_b, grip_w 1.0 -> 0.0) + Elbow Poles"]
    BLEND --> ATK["5. Pose Attacker with Grounded Foot IK + Constrained Arm IK (LiveRig)"]
    ATK --> FLUSHA["6. Exact Skinned-Mesh Floor Clamp for Seated / Kneeling / Lying Attacker"]
    FLUSHA --> REND["ModernGL Live3D Renderer + ImpactVFX Mat-Dust Shockwave"]
```

### Key Architectural Guarantees
- **Planted-Foot Standing Bent Poses (`vic_standing=True`)**: `vic_bent` and `vic_bent_deep` bend strictly at the hip hinge (`lean=68°..82°`) while locking both victim feet onto the mat via `vic_feet` IK.
- **Real-Bone Surface-Socket Hand IK (`_victim_surface_sockets`, `_attacker_grip_hands`)**:
  - Builds a local orthonormal torso frame `(right, fwd, up)` directly from the posed victim's actual 3D skinned bones (`Hips`, `Spine1`, `Spine2`, `Neck`, `Head`, `LeftArm`, `RightArm`).
  - Supports **13 anatomical surface grips**: `collar`, `facelock`, `ddt_lock`, `waist`, `rear_waist`, `cradle`, `powerbomb_lift`, `piledriver_lock`, `throat`, `wrist`, `ankles`, `sleeper`, `figure_four`.
  - Smoothly blends world targets between consecutive keyframes (`grip_a -> grip_b`) and scales into/out of holds via `grip_w ∈ [0, 1]` with anatomical outward-downward elbow pole hints fed straight into `LiveRig._chain_ik()`.
- **Height-Adaptive Separation (`sc_pair = 0.5 * (sc_a + sc_v)`)**: Scales victim carry offsets and lift heights dynamically to both rigs so cruiserweight-vs-powerhouse matchups (`owen` 70" vs. `hogan` 79") never float or clip torsos.
- **Exact Skinned-Mesh Floor Clamping (`_mesh_min_z_world`)**: Evaluates the subsampled rest vertices transformed by the live `skin` matrices in `< 0.1 ms` to place landing/kneeling/seated bodies flush on `MAT_H` (`0.0–1.1 in` precision, zero mat sinking) with realistic damped mat bounce (`p ∈ [1.0, 1.24]`).
- **Live SIM3D Integration (`src/render3d/sim_bridge.py`)**:
  - `rig_pair_sprites()` automatically invokes `grapple_library.evaluate_grapple_pair()` for all 12 core grapple families on live 3D rigs, passing real `hands`, `feet`, and `ground` overrides into `_live_item()` and spawning `ImpactVFXManager.spawn_slam_dust()` on exact `p = 1.0` impact.
  - `_live_lockup()` delegates to `evaluate_lockup_pair()` with real bone-anchored neck/elbow grips and anatomical elbow poles.
  - `_live_submission()` delegates to `evaluate_submission_pair()` across all 4 live 3D holds (`Sharpshooter`, `Sleeper Hold`, `Boston Crab`, `Figure-Four`).
