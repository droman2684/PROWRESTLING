# High-Damage Grapple Animation Frame Inventory

Exact per-wrestler and per-pose inventory of all **24 wrestlers × 42 additive poses = 1,008 new animation frames** generated for the **Tier-3 High Opponent Damage (66% through 100%)** grapple system.

## 1. Additive Sheet & Cache Architecture

- **Sheet Naming Pattern:** `assets/<id>_high_grapple_v2.png` (strictly additive; zero existing files modified)
- **Sheet Dimensions & Grid:** `1568 × 1260` RGBA/RGB chroma-green (`#208040`) packed in a `6 rows × 7 columns` (`224 × 210` px/cell) layout
- **Runtime Native Scaling:** Height-calibrated against each wrestler's untouched `idle` height (`CACHE_VERSION = 26` preserved untouched)
- **Sidecar 32-Bit Disk Cache:** `assets/cache_32bit/hg_v2/` (stores quantized native sprites + `R`/`L` foot origins + per-pose native anchor metadata JSON)
- **Bright-Green Gear Protection:** `preserve_bright_green=True` enforced for Mr. Perfect (`perfect`) and John Cena (`cena`)

## 2. Move Pose Allocation Breakdown

| Move | Button | Attacker Poses | Defender Poses | Reused / Shared Poses |
|---|---|---:|---:|---|
| **Standing Release Powerbomb** | `A` | 9 | 9 | `grapple_lock`, `vic_facelocked`, `mg_vic_pd_folded`, `mg_vic_pd_toeoff`, `vic_mat_bounce`, `idle`, `down` |
| **Rotating Spinebuster** | `B` | 7 | 6 | `grapple_lock`, `vic_facelocked`, `vic_mat_bounce`, `idle`, `down` |
| **Swinging Neckbreaker** | `X` | 6 | 5 | `grapple_lock`, `mg_vic_hb_held`, `vic_mat_bounce`, `getup_knee`, `getup_push`, `getup_rise`, `idle`, `down` |
| **Irish Whip** | `Y` | 0 | 0 | 100% shared 3-tier `IRISH_WHIP_SPEC` (zero duplication across Low/Medium/High) |

## 3. Exact 6×7 Sheet Layout (42 Dedicated Poses)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 |
|---:|---|---|---|---|---|---|---|
| 0 | `hg_pb_prep` | `hg_pb_crouch_deep` | `hg_pb_lift_rise` | `hg_pb_hoist_hi` | `hg_pb_apex_stand` | `hg_pb_drive_1` | `hg_pb_drive_2` |
| 1 | `hg_pb_release` | `hg_pb_impact_recoil` | `hg_vic_pb_curl` | `hg_vic_pb_inv_lift` | `hg_vic_pb_rot_up` | `hg_vic_pb_seated_apex` | `hg_vic_pb_tilt_back` |
| 2 | `hg_vic_pb_desc_1` | `hg_vic_pb_desc_2` | `hg_vic_pb_pre_imp` | `hg_vic_pb_impact` | `hg_sb_squat` | `hg_sb_carry` | `hg_sb_pivot_1` |
| 3 | `hg_sb_turn_34` | `hg_sb_drive_low` | `hg_sb_impact_low` | `hg_sb_withdraw` | `hg_vic_sb_air` | `hg_vic_sb_turn_1` | `hg_vic_sb_turn_2` |
| 4 | `hg_vic_sb_desc` | `hg_vic_sb_pre_imp` | `hg_vic_sb_impact` | `hg_nb_hold` | `hg_nb_pivot` | `hg_nb_swing_turn` | `hg_nb_fall_diag` |
| 5 | `hg_nb_land_side` | `hg_nb_roll_recover` | `hg_vic_nb_turn_1` | `hg_vic_nb_turn_2` | `hg_vic_nb_fall_diag` | `hg_vic_nb_pre_imp` | `hg_vic_nb_impact` |

## 4. Per-Pose Native Dimensions, Foot Origins & Anchors (Across All 24 Wrestlers)

Measurements extracted directly from live loaded 32-bit sprites (`640×360` native framebuffer pixels; `1 native px = 2.0 world units`).

| Pose Key | Bret (`bret`) W×H | Bret Origin X | Yokozuna (`yokozuna`) W×H | W×H Range Across All 24 | Native Anchor Keys |
|---|---|---:|---|---|---|
| `hg_pb_prep` | 100×96 | 41 | 113×82 | 100–116 × 82–97 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_crouch_deep` | 103×81 | 44 | 114×66 | 100–116 × 66–81 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_lift_rise` | 91×97 | 37 | 113×101 | 87–113 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_hoist_hi` | 62×96 | 34 | 76×106 | 56–107 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_apex_stand` | 61×96 | 32 | 77×106 | 56–107 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_drive_1` | 101×96 | 40 | 113×79 | 100–115 × 79–96 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_drive_2` | 103×80 | 39 | 113×61 | 100–115 × 61–80 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_release` | 102×74 | 41 | 113×65 | 99–115 × 58–74 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_pb_impact_recoil` | 103×90 | 40 | 113×71 | 100–115 × 71–90 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_curl` | 95×96 | 47 | 110×105 | 91–110 × 93–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_inv_lift` | 41×96 | 20 | 56×106 | 41–56 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_rot_up` | 89×95 | 44 | 97×106 | 89–101 × 93–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_seated_apex` | 75×76 | 37 | 92×78 | 75–92 × 76–95 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_tilt_back` | 103×63 | 51 | 111×104 | 99–116 × 61–104 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_desc_1` | 82×95 | 41 | 84×105 | 78–90 × 94–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_desc_2` | 103×76 | 51 | 112×87 | 101–116 × 73–87 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_pre_imp` | 103×62 | 51 | 113×65 | 101–116 × 56–66 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_pb_impact` | 103×56 | 51 | 114×57 | 101–116 × 53–61 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_squat` | 103×84 | 42 | 114×69 | 99–116 × 69–84 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_carry` | 90×97 | 36 | 108×106 | 78–108 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_pivot_1` | 92×96 | 38 | 104×106 | 75–104 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_turn_34` | 97×97 | 40 | 113×99 | 87–113 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_drive_low` | 103×80 | 41 | 113×64 | 100–115 × 64–80 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_impact_low` | 102×69 | 47 | 113×63 | 99–115 × 56–69 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_sb_withdraw` | 93×97 | 38 | 113×92 | 93–116 × 92–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_air` | 81×64 | 40 | 97×85 | 81–98 × 64–85 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_turn_1` | 99×55 | 49 | 110×99 | 99–116 × 55–99 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_turn_2` | 103×46 | 51 | 113×46 | 101–116 × 39–47 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_desc` | 103×47 | 51 | 114×46 | 100–115 × 41–49 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_pre_imp` | 102×49 | 51 | 114×49 | 100–116 × 43–53 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_sb_impact` | 103×54 | 51 | 113×54 | 101–117 × 50–57 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_hold` | 88×97 | 35 | 113×102 | 85–113 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_pivot` | 63×96 | 27 | 102×106 | 63–102 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_swing_turn` | 98×96 | 39 | 113×100 | 87–113 × 94–109 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_fall_diag` | 87×95 | 43 | 80×106 | 78–89 × 93–107 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_land_side` | 102×57 | 51 | 113×58 | 100–116 × 53–63 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_nb_roll_recover` | 71×87 | 35 | 113×78 | 71–116 × 68–87 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_nb_turn_1` | 58×97 | 29 | 68×106 | 49–68 × 94–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_nb_turn_2` | 102×96 | 60 | 103×106 | 99–116 × 79–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_nb_fall_diag` | 99×95 | 49 | 102×106 | 96–109 × 93–108 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_nb_pre_imp` | 103×60 | 51 | 113×62 | 101–116 × 54–64 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |
| `hg_vic_nb_impact` | 102×51 | 51 | 113×51 | 101–117 × 47–55 | `chest_cradle`, `crown`, `facelock_arm`, `foot`, `forehead`, `head`, `knee_top`, `lower_back`, `lower_hand`, `mid_back`, `neck_hold`, `seat_hips`, `shoulder_grip`, `shoulder_seat`, `thigh_pocket`, `upper_back`, `upper_hand`, `waist`, `wrist` |

## 5. All 24 Wrestlers — Sheet & Calibration Summary

| # | ID | Wrestler | Height (cm) | Untouched Source Sheet | Additive Sheet | Idle Native Size | Poses Loaded | Sheet Size (KB) |
|---:|---|---|---:|---|---|---|---:|---:|
| 1 | `bret` | BRET HART | 184 | `bret_hart_firepro.png` | `bret_high_grapple_v2.png` | 54×94 | 42/42 | 1059.8 |
| 2 | `owen` | OWEN HART | 180 | `owen_hart_firepro.png` | `owen_high_grapple_v2.png` | 58×92 | 42/42 | 1080.5 |
| 3 | `hogan` | HULK HOGAN | 198 | `hulk_hogan_firepro.png` | `hogan_high_grapple_v2.png` | 60×101 | 42/42 | 1023.7 |
| 4 | `warrior` | ULTIMATE WARRIOR | 194 | `ultimate_warrior_firepro.png` | `warrior_high_grapple_v2.png` | 59×99 | 42/42 | 1120.3 |
| 5 | `flair` | RIC FLAIR | 184 | `ric_flair_firepro.png` | `flair_high_grapple_v2.png` | 57×94 | 42/42 | 1013.9 |
| 6 | `sting` | STING | 190 | `sting_firepro.png` | `sting_high_grapple_v2.png` | 58×97 | 42/42 | 966.1 |
| 7 | `hall` | SCOTT HALL | 196 | `scott_hall_firepro.png` | `hall_high_grapple_v2.png` | 60×100 | 42/42 | 1035.2 |
| 8 | `nash` | KEVIN NASH | 208 | `kevin_nash_firepro.png` | `nash_high_grapple_v2.png` | 62×106 | 42/42 | 979.4 |
| 9 | `hbk` | SHAWN MICHAELS | 182 | `shawn_michaels_firepro.png` | `hbk_high_grapple_v2.png` | 56×93 | 42/42 | 1051.1 |
| 10 | `austin` | STONE COLD | 188 | `stone_cold_firepro.png` | `austin_high_grapple_v2.png` | 57×96 | 42/42 | 998.0 |
| 11 | `rock` | THE ROCK | 192 | `the_rock_firepro.png` | `rock_high_grapple_v2.png` | 59×98 | 42/42 | 985.8 |
| 12 | `ddp` | DDP | 192 | `ddp_firepro.png` | `ddp_high_grapple_v2.png` | 58×98 | 42/42 | 980.1 |
| 13 | `booker` | BOOKER T | 190 | `booker_t_firepro.png` | `booker_high_grapple_v2.png` | 58×97 | 42/42 | 979.5 |
| 14 | `piper` | RODDY PIPER | 184 | `roddy_piper_firepro.png` | `piper_high_grapple_v2.png` | 56×94 | 42/42 | 989.9 |
| 15 | `dibiase` | MILLION DOLLAR MAN | 188 | `million_dollar_man_firepro.png` | `dibiase_high_grapple_v2.png` | 57×96 | 42/42 | 1020.4 |
| 16 | `earthquake` | EARTHQUAKE | 202 | `earthquake_firepro.png` | `earthquake_high_grapple_v2.png` | 67×103 | 42/42 | 1101.8 |
| 17 | `yokozuna` | YOKOZUNA | 204 | `yokozuna_firepro.png` | `yokozuna_high_grapple_v2.png` | 91×104 | 42/42 | 1074.4 |
| 18 | `luger` | LEX LUGER | 194 | `lex_luger_firepro.png` | `luger_high_grapple_v2.png` | 59×99 | 42/42 | 1065.6 |
| 19 | `sid` | SYCHO SID | 208 | `sycho_sid_firepro.png` | `sid_high_grapple_v2.png` | 64×106 | 42/42 | 992.3 |
| 20 | `cena` | JOHN CENA | 188 | `john_cena_firepro.png` | `cena_high_grapple_v2.png` | 58×96 | 42/42 | 1037.5 |
| 21 | `macho` | MACHO MAN | 186 | `macho_man_firepro.png` | `macho_high_grapple_v2.png` | 57×95 | 42/42 | 1033.9 |
| 22 | `jake` | JAKE ROBERTS | 194 | `jake_roberts_firepro.png` | `jake_high_grapple_v2.png` | 59×99 | 42/42 | 974.5 |
| 23 | `perfect` | MR. PERFECT | 190 | `mr_perfect_firepro.png` | `perfect_high_grapple_v2.png` | 58×97 | 42/42 | 1043.9 |
| 24 | `rude` | RICK RUDE | 192 | `rick_rude_firepro.png` | `rude_high_grapple_v2.png` | 58×98 | 42/42 | 1067.8 |

*Generated deterministically from `research/high_damage_grapple_v2/visual_qa/high_frame_inventory_measurements.json`.*
