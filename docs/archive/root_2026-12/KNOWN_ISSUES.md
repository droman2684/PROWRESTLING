# Known Issues & Engineering Limitations

This document records verified edge cases, design trade-offs, and areas that remain outside the scope of the current 3D striking & grappling overhaul.

---

## 1. Classic 2D Sprite Mode vs. Live 3D Rig Pipeline
- **Scope Boundary**: The biomechanical striking system (`strike_library.py`, `strike_combat.py`), paired grappling solver (`grapple_library.py`), constrained IK (`live_rig.py`), and transition crossfading (`footwork.py`) power all **live 3D skeletal wrestlers** (`hogan`, `bret`, `owen`, `perfect`, `warrior`, `dibiase`, `hbk`, `macho`).
- **Unaffected Legacy Modes**: Classic 2D pixel/sprite mode (`main.py` when `sim_style != "sim3d"`) and pre-rendered billboard fallback actors intentionally retain their original animation pipelines so zero legacy functionality was broken.

## 2. Specialized Non-Throw Choreo Moves Fallback
- All 12 core grapple throw families (`body_slam`, `vertical_suplex`, `ddt`, `powerbomb`, `piledriver`, `german_suplex`, `backbreaker`, `hip_toss`, `snapmare`, `arm_drag`, `spinebuster`, `chokeslam`), all 4 live submissions (`sharpshooter`, `sleeper_hold`, `boston_crab`, `figure_four`), and the collar-and-elbow lock-up route directly through `grapple_library.py` with full Dual-Rig Surface-Socket Hand IK and exact skinned-mesh floor clamping.
- Specialty finishers (`LEG DROP`, `ELBOW DROP`) and corner/whip sequences (`_live_corner`, `_live_whip`, `_live_bridge_pin`) continue using their dedicated `choreo.py` / `sim_bridge.py` handlers seamlessly without regression.

## 3. Rear-Heel Pivot Measured as Ankle XY Motion (`forearm_smash`, `backhand_chop`)
- On bilateral strikes combining a lead step-in (`lead_step_y`) with a full rear-heel pivot (`rear_pivot = 1.0`), the forefoot (`RightToeBase`) stays anchored at `0.00 in` XY slide while the ankle joint (`RightFoot`) pivots ~`2.06 in` around the ball of the foot—authentic boxer/wrestler heel-pivot mechanics.

## 4. Single-Frame Foot Orientation Velocity on High-Spin Recovery (`superkick`)
- `superkick` execution bone rotation is **`39.3°`** per 60 FPS frame; one brief recovery-descent frame (`f=32/45`) reaches `73.4°` on `RightFoot` in unconstrained `bone_mats()`. During live gameplay (`sim_bridge.py`), `LiveRig.limit_speed()` automatically smooths this across 2–3 frames with zero visual pop.

## 5. No Finger-Bone Articulation (Morph-Only Open Hand vs. Fist)
- The Mixamo `.npz` rigs (`build/live/*.npz`) have 24 bones ending at `LeftHand`/`RightHand` with no individual phalangeal bones. Open-hand strikes (`backhand_chop`, `open_hand_slap`, `knee_lift`) and all grapples/holds use the rig's vertex-morph `fist` channel (`0.0` open vs `1.0` closed).

## 6. Eight Live 3D `.npz` Rigs Currently Exported
- The `build/live/` directory currently contains 8 exported live 3D rigs (`bret.npz`, `dibiase.npz`, `hbk.npz`, `hogan.npz`, `macho.npz`, `owen.npz`, `perfect.npz`, `warrior.npz`). Both `strike_library.py` and `grapple_library.py` scale automatically via `rig.height / 74.0` as additional `.npz` legends are exported.
