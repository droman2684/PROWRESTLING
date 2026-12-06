# Phase F–I — Ordered Remediation Plan

**Strategy:** Small, isolated, reversible patches in strict evidence-ranked order. After each patch, run `anim_audit_lab.py` and the full regression gate suite (`test_p0_movement_realism_gate.py`, `test_striking_mechanics_gate.py`, `test_grappling_mechanics_gate.py`).

## Ordered Patch Sequence

| Patch | Target Finding(s) | Files Modified | Hypothesis | Acceptance Gate |
|---|---|---|---|---|
| **P1** | ANIM-002, ANIM-004 | `src/render3d/headlook.py`, `src/render3d/sim_bridge.py`, `src/render3d/alive.py` | Removing the competing hit-impulse in `headlook`, continuously updating `headlook` (including `tie`/`hit`) with calibrated limits/velocity cap, and calming `alive.py` breathing shear & `shake_arms`/`neck_roll` will eliminate neck snaps (B01/B11/B12/B13) and idle arm jitter (B01). | `B01` NeckP95 <= 15°/s, ArmMax <= 60°/s; `B11` NeckP95 <= 70°/s; `B12/B13` NeckMax <= 250°/s; all existing gates PASS. |
| **P2** | ANIM-001, ANIM-005 | `src/render3d/footwork.py`, `src/render3d/live_rig.py`, `src/render3d/sim_bridge.py` | Replacing raw linear XYZ limb blending in `FW.crossfade` and `FW.locomotion` with segment-length-preserving directional blending (`blend_pose_hierarchy`), plus an anatomical forearm hinge guard in `LiveRig.bone_mats`, will eliminate 1,970–3,600 °/s arm whips and the 6.2° elbow collapse in `B03`–`B07`, `B14`, `B16`. | `B03/B04/B05/B06/B07/B16` ArmMax < 900°/s, ElbMin >= 30°; all existing gates PASS. |
| **P3** | ANIM-003 | `src/render3d/footwork.py` | Adding reach-aware foot-lock release, mode-change/turn lock cleanup, tighter contact threshold (`0.65 in`), symmetric neutral walk scaling, and natural low-speed braking / backpedal / sidestep footwork will dramatically reduce planted foot sliding across `B03`, `B04`, `B06`, `B07`, `B15`, `B18_owen`, `B18_vader`. | Major reduction in `Drift95` across all locomotion scenarios; symmetric L/R foot clearance; `test_p0_movement_realism_gate.py` (incl. Gate 9) PASS. |
| **P4** | Phase I Validation & Tests | `tests/test_human_movement_audit_gate.py`, `tools/anim_audit_lab.py` | Add a permanent automated unit + integration regression gate covering quaternion/hierarchy blending, neck stability, elbow bounds, arm speed caps, and foot planting, then capture full `after` metrics & side-by-side visual comparisons. | All new + existing test suites PASS; visual contact sheets reviewed and documented in `05_validation.md` & `06_handoff.md`. |

## Rollback Plan

Every patch edits only localized functions in `src/render3d/`. Because uncommitted user work exists in the repository, rollback of any failed patch will be done strictly via targeted `edit_file` reversal of our own changes (NEVER `git reset` or `git checkout -- .`).
