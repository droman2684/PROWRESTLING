# Medium-Damage Grapple Animation Frame Inventory

Exact per-wrestler and per-pose inventory of all **24 wrestlers × 42 additive poses = 1,008 new animation frames** generated for the **Tier-2 Medium Opponent Damage (33% to <66%)** grapple system.

## 1. Additive Sheet & Cache Architecture

- **Sheet Naming Pattern:** `assets/<id>_medium_grapple_v2.png` (strictly additive; zero existing files modified)
- **Sheet Dimensions & Grid:** `1568 × 1260` RGBA/RGB chroma-green (`#208040`) packed in a `6 rows × 7 columns` (`224 × 210` px/cell) layout
- **Runtime Native Scaling:** Height-calibrated against each wrestler's untouched `idle` height (`CACHE_VERSION = 26` preserved untouched)
- **Sidecar 32-Bit Disk Cache:** `assets/cache_32bit/mg_v2/` (stores quantized native sprites + `R`/`L` foot origins + per-pose native anchor metadata JSON)
- **Bright-Green Gear Protection:** `preserve_bright_green=True` enforced for Mr. Perfect (`perfect`) and John Cena (`cena`)

## 2. Move Pose Allocation Breakdown

| Move | Button | Attacker Poses | Defender Poses | Reused / Shared Poses |
|---|---|---:|---:|---|
| **Vertical Suplex** | `A` | 8 | 6 | `grapple_lock`, `facelock`, `vic_facelocked`, `vic_mat_bounce`, `getup_knee`, `getup_push`, `getup_rise`, `idle`, `down` |
| **Piledriver** | `B` | 10 | 10 | `grapple_lock`, `facelock`, `vic_facelocked`, `getup_knee`, `getup_push`, `getup_rise`, `idle`, `down` |
| **Headbutt** | `X` | 5 | 3 | `grapple_lock`, `idle`, `hit` (standing stagger finish — never knockdown!) |
| **Irish Whip** | `Y` | 0 | 0 | 100% shared Step-1 Low-Damage `IRISH_WHIP_SPEC` (`whip_pull`, `whip_hurl`, `fg_vic_whip_spin`, `run`) |

## 3. Exact 6×7 Sheet Layout (42 Dedicated Poses)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 |
|---:|---|---|---|---|---|---|---|
| 0 | `mg_sup_crouch` | `mg_sup_lift_mid` | `mg_sup_apex` | `mg_sup_fall_1` | `mg_sup_fall_2` | `mg_sup_fall_3` | `mg_sup_impact` |
| 1 | `mg_sup_roll` | `mg_vic_sup_toeoff` | `mg_vic_sup_diag_up` | `mg_vic_sup_near_inv` | `mg_vic_sup_inverted` | `mg_vic_sup_desc_1` | `mg_vic_sup_desc_2` |
| 2 | `mg_vic_sup_desc_3` | `mg_pd_wide_crouch` | `mg_pd_lift_mid` | `mg_pd_apex_hold` | `mg_pd_drop_1` | `mg_pd_drop_2` | `mg_pd_drop_3` |
| 3 | `mg_pd_sit_impact` | `mg_pd_sit_release` | `mg_pd_turn_hand` | `mg_vic_pd_folded` | `mg_vic_pd_toeoff` | `mg_vic_pd_diag_inv` | `mg_vic_pd_inverted` |
| 4 | `mg_vic_pd_drop` | `mg_vic_pd_impact` | `mg_vic_pd_tip_away` | `mg_vic_pd_roll_out` | `mg_vic_pd_back_roll` | `mg_hb_grip` | `mg_hb_cock` |
| 5 | `mg_hb_lunge` | `mg_hb_contact` | `mg_hb_recoil` | `mg_vic_hb_held` | `mg_vic_hb_impact` | `mg_vic_hb_stagger_1` | `mg_vic_hb_stagger_2` |

## 4. Per-Pose Native Dimensions, Foot Origins & Anchors (Across All 24 Wrestlers)

Measurements extracted directly from live loaded 32-bit sprites (`640×360` native framebuffer pixels; `1 native px = 2.0 world units`).

| Pose Key | Bret (`bret`) W×H | Bret Origin X | Yokozuna (`yokozuna`) W×H | W×H Range Across All 24 | Native Anchor Keys |
|---|---|---:|---|---|---|
| `mg_sup_crouch` | 103×93 | 42 | 114×77 | 101–116 × 77–93 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_lift_mid` | 90×97 | 36 | 104×106 | 74–104 × 95–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_apex` | 63×96 | 37 | 75×106 | 58–98 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_fall_1` | 84×96 | 42 | 95×106 | 81–98 × 93–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_fall_2` | 103×85 | 51 | 114×99 | 101–115 × 83–100 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_fall_3` | 103×64 | 51 | 113×75 | 97–115 × 56–101 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_impact` | 103×51 | 51 | 114×50 | 101–116 × 45–54 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_sup_roll` | 71×87 | 35 | 114×78 | 71–115 × 69–87 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_toeoff` | 102×71 | 51 | 114×83 | 100–115 × 70–83 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_diag_up` | 93×96 | 46 | 106×106 | 89–106 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_near_inv` | 51×96 | 25 | 59×106 | 48–59 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_inverted` | 33×97 | 16 | 45×106 | 33–45 × 95–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_desc_1` | 53×96 | 26 | 58×106 | 50–59 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_desc_2` | 96×96 | 48 | 100×106 | 93–106 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_sup_desc_3` | 103×63 | 51 | 114×69 | 101–116 × 58–69 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_wide_crouch` | 103×85 | 43 | 114×69 | 100–115 × 69–85 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_lift_mid` | 96×97 | 40 | 113×94 | 93–113 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_apex_hold` | 88×96 | 36 | 102×106 | 73–102 × 95–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_drop_1` | 104×93 | 44 | 113×94 | 91–113 × 93–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_drop_2` | 92×79 | 41 | 104×91 | 81–104 × 79–94 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_drop_3` | 93×75 | 47 | 102×85 | 81–102 × 75–88 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_sit_impact` | 89×66 | 43 | 110×74 | 77–110 × 66–78 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_sit_release` | 95×78 | 55 | 114×80 | 86–114 × 78–94 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_pd_turn_hand` | 89×81 | 34 | 114×58 | 89–115 × 48–81 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_folded` | 103×93 | 41 | 114×77 | 100–115 × 77–93 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_toeoff` | 103×69 | 51 | 113×83 | 100–115 × 68–83 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_diag_inv` | 67×96 | 33 | 75×105 | 62–75 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_inverted` | 48×96 | 24 | 61×106 | 48–61 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_drop` | 58×95 | 29 | 73×106 | 58–73 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_impact` | 62×95 | 31 | 81×105 | 62–81 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_tip_away` | 95×96 | 47 | 101×105 | 94–106 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_roll_out` | 103×62 | 51 | 113×70 | 101–116 × 57–70 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_pd_back_roll` | 103×50 | 51 | 114×51 | 100–116 × 44–55 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_hb_grip` | 86×97 | 34 | 114×102 | 86–114 × 95–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_hb_cock` | 96×96 | 38 | 109×106 | 81–109 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_hb_lunge` | 94×97 | 37 | 114×92 | 94–117 × 92–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_hb_contact` | 100×97 | 41 | 114×81 | 100–116 × 81–97 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_hb_recoil` | 87×97 | 33 | 114×103 | 86–114 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_hb_held` | 63×96 | 26 | 103×106 | 63–103 × 95–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_hb_impact` | 94×96 | 55 | 101×106 | 91–106 × 86–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_hb_stagger_1` | 103×93 | 59 | 103×106 | 101–116 × 75–106 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `mg_vic_hb_stagger_2` | 60×97 | 30 | 69×106 | 50–69 × 95–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `shoulder_grip`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |

## 5. All 24 Wrestlers — Sheet & Calibration Summary

| # | ID | Wrestler | Height (cm) | Untouched Source Sheet | Additive Sheet | Idle Native Size | Poses Loaded | Sheet Size (KB) |
|---:|---|---|---:|---|---|---|---:|---:|
| 1 | `bret` | BRET HART | 184 | `bret_hart_firepro.png` | `bret_medium_grapple_v2.png` | 54×94 | 42/42 | 1044.0 |
| 2 | `owen` | OWEN HART | 180 | `owen_hart_firepro.png` | `owen_medium_grapple_v2.png` | 58×92 | 42/42 | 1098.8 |
| 3 | `hogan` | HULK HOGAN | 198 | `hulk_hogan_firepro.png` | `hogan_medium_grapple_v2.png` | 60×101 | 42/42 | 1042.8 |
| 4 | `warrior` | ULTIMATE WARRIOR | 194 | `ultimate_warrior_firepro.png` | `warrior_medium_grapple_v2.png` | 59×99 | 42/42 | 1137.1 |
| 5 | `flair` | RIC FLAIR | 184 | `ric_flair_firepro.png` | `flair_medium_grapple_v2.png` | 57×94 | 42/42 | 1026.4 |
| 6 | `sting` | STING | 190 | `sting_firepro.png` | `sting_medium_grapple_v2.png` | 58×97 | 42/42 | 980.3 |
| 7 | `hall` | SCOTT HALL | 196 | `scott_hall_firepro.png` | `hall_medium_grapple_v2.png` | 60×100 | 42/42 | 1040.3 |
| 8 | `nash` | KEVIN NASH | 208 | `kevin_nash_firepro.png` | `nash_medium_grapple_v2.png` | 62×106 | 42/42 | 994.4 |
| 9 | `hbk` | SHAWN MICHAELS | 182 | `shawn_michaels_firepro.png` | `hbk_medium_grapple_v2.png` | 56×93 | 42/42 | 1067.0 |
| 10 | `austin` | STONE COLD | 188 | `stone_cold_firepro.png` | `austin_medium_grapple_v2.png` | 57×96 | 42/42 | 1009.8 |
| 11 | `rock` | THE ROCK | 192 | `the_rock_firepro.png` | `rock_medium_grapple_v2.png` | 59×98 | 42/42 | 999.7 |
| 12 | `ddp` | DDP | 192 | `ddp_firepro.png` | `ddp_medium_grapple_v2.png` | 58×98 | 42/42 | 995.1 |
| 13 | `booker` | BOOKER T | 190 | `booker_t_firepro.png` | `booker_medium_grapple_v2.png` | 58×97 | 42/42 | 1002.6 |
| 14 | `piper` | RODDY PIPER | 184 | `roddy_piper_firepro.png` | `piper_medium_grapple_v2.png` | 56×94 | 42/42 | 1001.9 |
| 15 | `dibiase` | MILLION DOLLAR MAN | 188 | `million_dollar_man_firepro.png` | `dibiase_medium_grapple_v2.png` | 57×96 | 42/42 | 1038.0 |
| 16 | `earthquake` | EARTHQUAKE | 202 | `earthquake_firepro.png` | `earthquake_medium_grapple_v2.png` | 67×103 | 42/42 | 1132.6 |
| 17 | `yokozuna` | YOKOZUNA | 204 | `yokozuna_firepro.png` | `yokozuna_medium_grapple_v2.png` | 91×104 | 42/42 | 1121.9 |
| 18 | `luger` | LEX LUGER | 194 | `lex_luger_firepro.png` | `luger_medium_grapple_v2.png` | 59×99 | 42/42 | 1089.3 |
| 19 | `sid` | SYCHO SID | 208 | `sycho_sid_firepro.png` | `sid_medium_grapple_v2.png` | 64×106 | 42/42 | 1008.3 |
| 20 | `cena` | JOHN CENA | 188 | `john_cena_firepro.png` | `cena_medium_grapple_v2.png` | 58×96 | 42/42 | 1055.4 |
| 21 | `macho` | MACHO MAN | 186 | `macho_man_firepro.png` | `macho_medium_grapple_v2.png` | 57×95 | 42/42 | 1053.6 |
| 22 | `jake` | JAKE ROBERTS | 194 | `jake_roberts_firepro.png` | `jake_medium_grapple_v2.png` | 59×99 | 42/42 | 995.7 |
| 23 | `perfect` | MR. PERFECT | 190 | `mr_perfect_firepro.png` | `perfect_medium_grapple_v2.png` | 58×97 | 42/42 | 1067.0 |
| 24 | `rude` | RICK RUDE | 192 | `rick_rude_firepro.png` | `rude_medium_grapple_v2.png` | 58×98 | 42/42 | 1096.6 |

*Generated deterministically from `research/medium_grapple_v2/visual_qa/frame_inventory_measurements.json`.*
