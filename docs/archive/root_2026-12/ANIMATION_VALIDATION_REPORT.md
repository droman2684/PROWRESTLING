# Medium-Damage Grapple Animation Validation Report

## 1. Visual QA Methodology

All three new Tier-2 Medium-Damage grapple moves (**Vertical Suplex**, **Piledriver**, **Headbutt**) plus the shared **Irish Whip** were executed inside the real `MatchSimulation` + 640×360/1280×720 32-bit arcade renderer (`tools/verify_medium_grapple_visuals.py` and `tools/verify_high_grapple_visuals.py`), captured frame-by-frame into enlarged 2× nearest-neighbor contact sheets and 60 Hz PNG sequences, encoded into both real-time (30 fps) and 0.25× slow-motion (15 fps) animated GIF clips, and **directly inspected visually frame-by-frame**.

## 2. Pairings & Facing Directions Validated

| Pairing Tag | Attacker -> Defender | Body-Type Test | Facing | Moves Validated |
|---|---|---|---|---|
| `similar_R` | Bret Hart -> Shawn Michaels | Similar height/weight | Right (`R`) | Vertical Suplex, Piledriver, Headbutt |
| `similar_L` | Bret Hart -> Shawn Michaels | Mirror symmetry check | Left (`L`) | Vertical Suplex, Piledriver, Headbutt |
| `small_vs_heavy` | Shawn Michaels -> Yokozuna | Small lifting super-heavyweight | Right (`R`) | Vertical Suplex, Piledriver, Headbutt |
| `heavy_vs_small` | Yokozuna -> Shawn Michaels | Super-heavyweight vs smaller opponent | Left (`L`) | Vertical Suplex, Piledriver, Headbutt |
| `heavy_vs_heavy` | Hulk Hogan -> Kevin Nash | Heavyweight vs giant | Right (`R`) | Vertical Suplex, Piledriver, Headbutt |
| `all_24_coverage` | All 24 Legends | Complete roster & bright-green attire audit | `R` & `L` | Vertical Suplex, Piledriver, Headbutt |

## 3. Defects Identified During Direct Visual Inspection & Verified Fixes

### Pass 1 — Sprite-Sheet Visual Inspection (`bret`, `yokozuna`, `perfect`)
1. **Dual-Wrestler Source Cell Leak on Bret & Owen (`b1[4]`):** On `bret_hart_firepro.png` and `owen_hart_firepro.png`, cell `b1[4]` depicts a two-wrestler lockup, which leaked into `mg_sup_roll_out` and `mg_pd_turn_hands`.
   - **Fix:** Switched `getup_raw = b2[4]` across all 24 wrestlers (`b2[4]` is a verified single-wrestler pose on all 24 sheets). Verified clean on re-inspection.
2. **Headbutt Impact Scanline Face Smear (`mg_vic_hb_impact`):** Per-row horizontal head-shift slicing in `_compose_headbutt_pose` smeared facial features on impact.
   - **Fix:** Replaced scanline slicing with rigid-pivot torso rotation (`_rigid_pivot_pose`), producing crisp anatomical head recoil with intact outlines and faces.
3. **Headbutt Setup Pose Showing Punch Wind-Up (`mg_vic_hb_held`):** Using `b1[1]` showed a punch wind-up on Yokozuna and Mr. Perfect.
   - **Fix:** Switched `mg_vic_hb_held` to universal braced standing base `b0[0]` (`idle_raw`).
4. **Piledriver Waist-Fold Seam (`mg_vic_pd_folded`):** Visible waist step between upper and lower halves.
   - **Fix:** Tightened waist overlap and curved seated torso transition in `src/medium_grapple_v2_synth.py`.

### Pass 2 — In-Engine Rendered Contact Sheet Inspection
5. **Premature Z-Float on Grounded Setup Pose (`mg_vic_pd_folded` at `t=7`):** Contact-anchor vertical solving lifted `mg_vic_pd_folded` to `z=36` before the lift phase began.
   - **Fix (`src/grapple_moves_v2.py`):** Locked `if row.vic_u <= 0.0: vic_z = 0.0` in `evaluate_tick_move_frame()` so grounded setup poses keep boots firmly planted on the mat. Re-inspected `piledriver_similar_R_sheet.png`: `t=07` now renders at `z=0` with boots solidly planted!
6. **Suplex `t=10` Non-Monotonic Z-Dip & Piledriver Drop Curve:** Smoothed monotonic lift/drop elevation trajectories (`VERTICAL_SUPLEX_SPEC` apex `z=84`; `PILEDRIVER_SPEC` smooth climb `14 -> 28 -> 44 -> 37` and spike `33 -> 39 -> 28 -> 17 -> 0`) and widened attacker recovery separation during getup (`atk_f` step-away) so attacker boots never overlap defender's downed torso.
7. **Headbutt Forehead Contact Gap (`t=11–12`):** Adjusted `HEADBUTT_SPEC` forehead contact bias to `(-8.0, 0.0)` for exact forehead-to-forehead impact with centered starburst spark and immediate standing stagger (`z=0` throughout; zero knockdown).

## 4. Final Verified Visual Quality Checklist

- [x] **Vertical Suplex (`66t`, imp `34`):** Crisp facelock -> squat -> smooth monotonic inverted hoist (`z=84`) -> coordinated backward fall -> flat back impact -> attacker rolls cleanly right and stands up (`getup_knee -> getup_push -> getup_rise -> idle`).
- [x] **Piledriver (`72t`, imp `36` + tip-over `49`):** Planted fold (`z=0`) -> inverted tuck -> authentic belly-to-belly vertical hold -> sit-out skull spike -> defender tips forward onto back -> attacker stands cleanly.
- [x] **Headbutt (`30t`, imp `11`):** Rapid collar hold -> cock back -> lunge -> dead-center forehead impact with hit-flash -> attacker recoils while defender staggers backward standing (never knocked down).
- [x] **Irish Whip (`26t`, rel `18`):** 100% shared Step-1 Low-Damage animation and physics.
- [x] **Palette & Proportion Integrity:** Mr. Perfect's bright-green singlet and all 24 wrestlers' proportions, outlines, and camera perspective match original art seamlessly.

## 5. Visual Proof Artifacts & Animated Clips

- Contact Sheets: `research/medium_grapple_v2/visual_qa/` (15 pairing sheets + `all_24_wrestlers_medium_grapple_coverage.png`)
- Real-Time (30 fps) & 0.25× Slow-Motion (15 fps) GIF Clips (`research/medium_grapple_v2/visual_qa/clips/`):
  - `vertical_suplex_realtime.gif` (34f, 2,370 KB) & `vertical_suplex_slowmo_025x.gif` (66f, 4,299 KB)
  - `piledriver_realtime.gif` (37f, 2,446 KB) & `piledriver_slowmo_025x.gif` (72f, 4,616 KB)
  - `headbutt_realtime.gif` (16f, 1,125 KB) & `headbutt_slowmo_025x.gif` (30f, 2,055 KB)
