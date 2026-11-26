# High-Damage Grapple Visual Validation Report

## 1. Visual QA Methodology

All three Tier-3 High-Damage grapple moves (**Standing Release Powerbomb**, **Rotating Spinebuster**, **Swinging Neckbreaker**) plus shared **Irish Whip** were executed at `80%` defender damage inside the live `MatchSimulation` + 640×360/1280×720 32-bit renderer (`tools/verify_high_grapple_visuals.py`), captured across **6 body-type/facing pairings** (18 contact sheets) plus a **full 24-wrestler in-engine coverage sweep**, exported as full 60 Hz frame sequences, encoded into real-time (30 fps) & 0.25× slow-motion (15 fps) animated GIF clips (`tools/encode_grapple_gifs.py`), and **directly inspected visually across multiple refinement passes**.

## 2. Pairings & Facing Directions Validated

| Pairing Tag | Attacker -> Defender | Body-Type Scenario | Facing | Moves Captured |
|---|---|---|---|---|
| `similar_R` | Bret Hart -> Shawn Michaels | Similar height/weight | Right (`R`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `similar_L` | Bret Hart -> Shawn Michaels | Exact Left-facing mirror symmetry | Left (`L`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `small_vs_small` | Shawn Michaels -> Owen Hart | Compact agile pairing | Right (`R`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `small_vs_heavy` | Shawn Michaels -> Yokozuna | Small wrestler lifting super-heavyweight | Right (`R`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `heavy_vs_small` | Yokozuna -> Shawn Michaels | Super-heavyweight slamming compact opponent | Left (`L`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `heavy_vs_heavy` | Hulk Hogan -> Kevin Nash | Heavyweight vs 7-foot giant | Right (`R`) | Powerbomb, Spinebuster, Swinging Neckbreaker |
| `all_24_coverage` | All 24 Legends | Complete roster climax verification | `R` & `L` | 8 Powerbombs, 8 Spinebusters, 8 Swinging Neckbreakers |

## 3. Defects Caught During Direct Visual Inspection & Verified Fixes

### Pass 1 — Additive Sprite-Sheet Audit (`bret`, `perfect`, `yokozuna`)
1. **Seated Perch Knee Gap & Protruding Horizontal Shin Stub (`hg_vic_pb_seated_apex`, `hg_vic_pb_tilt_back`, `hg_vic_sb_air`):**
   - Initial `_compose_seated_high_perch` placed the hanging shin slightly past the thigh end and cut `up_crop` too low (`0.58 * uh`), leaving a slight knee gap, a tiny horizontal kick-foot nub past the knee, and a flat rear-thigh stump under the seated trunks.
   - **Fix (`src/high_grapple_v2_synth.py`):** Raised trunk crop cleanly to `0.51 * uh` (above standing leg split), trimmed horizontal thigh cleanly at knee (`k_wx + 0.23 * idle_h`), and overlapped the hanging shin/boot solidly at `knee_x = hip_x + 0.60 * tcw`. Re-inspected on Bret, Mr. Perfect, and Yokozuna: 42/42 clean cells with seamless 90° seated knees and 100% preserved bright-green attire on Mr. Perfect!

### Pass 2 — Live In-Engine Contact Sheet Inspection (`similar_R`, `small_vs_heavy`, `heavy_vs_small`, `heavy_vs_heavy`, `similar_L`, `all_24`)
2. **Powerbomb Shoulder-Perch Air Gap (`t=22–25`):**
   - Positive vertical `contact_bias=(2.0, +6/+8)` lifted the seated defender to `z=105–107`, creating ~4–6 px of air between the attacker's raised hands and the defender's seated thighs.
   - **Fix (`src/grapple_moves_v2.py`):** Tuned `contact_bias` to `(0.0, -4.0)` / `(0.0, -2.0)` (`z=95–97` on Bret->HBK, `z=94–96` on HBK->Yokozuna). Re-inspection confirmed the defender's hips/thighs lock firmly onto the attacker's shoulders and raised hands across every height pairing!
3. **Spinebuster Overhead Arms & Accidental Defender Inversion (`t=16–22`):**
   - Initial `hg_sb_turn_34` used `l_base` (raised overhead arms), and `hg_vic_sb_turn_1`/`turn_2` used `_bend_supine_body(..., overall_deg=54/34)` which tilted the defender nearly head-down like a Powerbomb.
   - **Fix (`src/high_grapple_v2_synth.py` & `src/grapple_moves_v2.py`):** Re-authored `hg_sb_turn_34` from waist-hugging `g_base`, re-authored `hg_vic_sb_turn_1` via upright-to-reclined seated carry (`overall_deg=18`) and `hg_vic_sb_turn_2`/`desc` via horizontal back-first angles (`-16 -> -6 -> -2 -> 0`), and lowered carry peak to `z=36–38`. Re-inspection of `Hogan -> Nash` and `Bret -> HBK` confirmed a textbook Arn Anderson-style waist-wrapped 180° Spinebuster with ZERO inversion!
4. **Swinging Neckbreaker Raised Arms During Spin (`t=13–16`):**
   - Initial `hg_nb_swing_turn` used `l_base`, briefly throwing attacker's arms upward during the neckbreaker spin.
   - **Fix (`src/high_grapple_v2_synth.py`):** Switched `hg_nb_swing_turn` to braced `g_base` leaning back (`torso_deg=16`, `arm_extend=0.10`), maintaining a continuous neck/shoulder wrap into the diagonal snap drop!

## 4. Final Verified Visual Quality Checklist

- [x] **Standing Release Powerbomb (`78t`, imp `48`):** Grounded crouch (`z=0`) -> heavy inverted hoist -> iconic elevated seated shoulder perch (`z=91–97`) -> violent standing release drop -> grounded knee-dip recoil (`hg_pb_impact_recoil`; NO sit-out, NO auto-pin).
- [x] **Rotating Spinebuster (`66t`, imp `39`):** Visibly shorter waist-high carry (`z=36–38`) -> zero inversion -> waist-wrapped 180° lateral rotation (`dy=±10 px`) -> flat back-first slam with starburst & mat bounce -> clean standing withdraw (NO auto-pin).
- [x] **Swinging Neckbreaker (`60t`, imp `32`):** Side-by-side neck wrap -> continuous-arm rotational pivot (`dy=±8 px`) -> low synchronized diagonal snap (`z<=14`) -> crisp back/shoulder impact -> smooth grounded roll-to-knee recovery (`getup_knee -> getup_push -> getup_rise -> idle`).
- [x] **All 24 Wrestlers & Both Facings (`R`/`L`):** Confirmed zero floating, zero clipping, zero palette corruption (including Mr. Perfect & John Cena neon green), and exact mirror symmetry.

## 5. Visual Proof Artifacts & Animated Clips

- 18 Pairing Contact Sheets + `all_24_wrestlers_high_grapple_coverage.png`: `research/high_damage_grapple_v2/visual_qa/`
- Real-Time (30 fps) & 0.25× Slow-Motion (15 fps) GIF Clips (`research/high_damage_grapple_v2/visual_qa/clips/`):
  - `powerbomb_realtime.gif` (40f, 2,564 KB) & `powerbomb_slowmo_025x.gif` (78f, 4,321 KB)
  - `spinebuster_realtime.gif` (34f, 2,377 KB) & `spinebuster_slowmo_025x.gif` (66f, 4,595 KB)
  - `swinging_neckbreaker_realtime.gif` (31f, 2,125 KB) & `swinging_neckbreaker_slowmo_025x.gif` (60f, 4,034 KB)
