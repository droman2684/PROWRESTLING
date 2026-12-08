# High-Damage Animation Timelines (60 Hz Authoritative Specification)

All grapple timelines are driven by the fixed-60 Hz simulation engine (`src/grapple_moves_v2.py` -> `evaluate_tick_move_frame()`), operating on a single shared paired timeline with explicit attacker/defender pose keys, world offsets (`atk_f`, `atk_u`, `vic_f`, `vic_u`, lateral `atk_l`, `vic_l`), draw-order layering (`atk_in_front`), native contact anchors, and exact SFX event ticks.

## Timing & Physical Elevation Summary

| Move | Button | Tier | Total Ticks | Duration (s) | Primary Impact / Release | Peak Defender Z (world u) | Peak Lateral Arc (`dy`) | End States (Atk / Def) |
|---|---|---|---:|---:|---:|---:|---:|---|
| **Powerbomb** | `A` | HIGH (`66–100%`) | 78 | 1.30s | Tick `48` | ~91–97 | 0 px | `idle` / `down` |
| **Spinebuster** | `B` | HIGH (`66–100%`) | 66 | 1.10s | Tick `39` | ~36–38 | ±10 px | `idle` / `down` |
| **Swinging Neckbreaker** | `X` | HIGH (`66–100%`) | 60 | 1.00s | Tick `32` | ~14 | ±8 px | `idle` / `down` |
| **Irish Whip (Shared)** | `Y` | ALL (`0–100%`) | 26 | 0.43s | Release Tick `18` | 0 | 0 px | `idle` / `rope_run` |

## A Button (High Damage `66%–100%`) — Standing Release Powerbomb

Classic standing release Powerbomb (NO sit-out drop, NO automatic pin). Communicates heavy effort on initial hoist, dramatic inverted lift, elevated seated shoulder perch (`z=91–97`), violent downward release slam (`t=48`), and standing knee-dip recoil.

- **End Tick:** `78` (1.30 s @ 60 Hz)
- **Primary Impact Tick:** `48` | **Release Tick:** `None`
- **Audio Cue Schedule:** `t=4` `grab`, `t=14` `lift`, `t=34` `whiff`, `t=48` `slam_heavy`, `t=51` `bounce`
- **Final Gameplay States:** Attacker -> `idle`, Defender -> `down`

| Ticks | Attacker Pose | Defender Pose | Atk `(F, U, L)` | Def `(F, U, L)` | Atk Front | Contact Anchor | Grip | Trail |
|---|---|---|---|---|---:|---|---|---:|
| `00–02` | `grapple_lock` | `grapple_lock` | `(-30, 0, +0)` | `(+30, 0, +0)` | Yes | — | `collar` | No |
| `03–05` | `hg_pb_prep` | `vic_facelocked` | `(-24, 0, +0)` | `(+22, 0, +0)` | Yes | `upper_hand->waist` | `waist` | No |
| `06–08` | `hg_pb_prep` | `mg_vic_pd_folded` | `(-22, 0, +0)` | `(+20, 0, +0)` | Yes | `upper_hand->waist` | `waist` | No |
| `09–11` | `hg_pb_crouch_deep` | `mg_vic_pd_toeoff` | `(-20, 0, +0)` | `(+18, 12, +0)` | Yes | — | `waist` | No |
| `12–14` | `hg_pb_lift_rise` | `hg_vic_pb_curl` | `(-18, 0, +0)` | `(+14, 30, +0)` | Yes | — | `waist` | No |
| `15–17` | `hg_pb_lift_rise` | `hg_vic_pb_inv_lift` | `(-14, 0, +0)` | `(+10, 56, +0)` | Yes | — | `shoulder` | No |
| `18–20` | `hg_pb_hoist_hi` | `hg_vic_pb_rot_up` | `(-12, 0, +0)` | `(+4, 82, +0)` | No | — | `shoulder` | No |
| `21–23` | `hg_pb_apex_stand` | `hg_vic_pb_seated_apex` | `(-12, 0, +0)` | `(+0, 94, +0)` | No | `shoulder_seat->seat_hips` | `overhead` | No |
| `24–27` | `hg_pb_apex_stand` | `hg_vic_pb_seated_apex` | `(-12, 0, +0)` | `(+0, 96, +0)` | No | `shoulder_seat->seat_hips` | `overhead` | No |
| `28–30` | `hg_pb_drive_1` | `hg_vic_pb_tilt_back` | `(-10, 0, +0)` | `(+18, 86, +0)` | No | — | `shoulder` | No |
| `31–33` | `hg_pb_drive_1` | `hg_vic_pb_desc_1` | `(-8, 0, +0)` | `(+34, 68, +0)` | No | — | `shoulder` | Yes |
| `34–36` | `hg_pb_drive_1` | `hg_vic_pb_desc_1` | `(-6, 0, +0)` | `(+48, 50, +0)` | Yes | — | `waist` | Yes |
| `37–39` | `hg_pb_drive_2` | `hg_vic_pb_desc_2` | `(-4, 0, +0)` | `(+60, 34, +0)` | Yes | — | `waist` | Yes |
| `40–42` | `hg_pb_drive_2` | `hg_vic_pb_desc_2` | `(-4, 0, +0)` | `(+68, 20, +0)` | Yes | — | `none` | Yes |
| `43–45` | `hg_pb_drive_2` | `hg_vic_pb_pre_imp` | `(-4, 0, +0)` | `(+74, 10, +0)` | Yes | — | `none` | Yes |
| `46–47` | `hg_pb_release` | `hg_vic_pb_pre_imp` | `(-6, 0, +0)` | `(+78, 4, +0)` | Yes | — | `none` | Yes |
| `48–49` | `hg_pb_impact_recoil` | `hg_vic_pb_impact` | `(-8, 0, +0)` | `(+80, 0, +0)` | Yes | — | `none` | No |
| `50–52` | `hg_pb_impact_recoil` | `vic_mat_bounce` | `(-10, 0, +0)` | `(+84, 10, +0)` | Yes | — | `none` | No |
| `53–56` | `hg_pb_impact_recoil` | `down` | `(-16, 0, +0)` | `(+88, 0, +0)` | Yes | — | `none` | No |
| `57–62` | `grapple_lock` | `down` | `(-24, 0, +0)` | `(+88, 0, +0)` | Yes | — | `none` | No |
| `63–69` | `idle` | `down` | `(-28, 0, +0)` | `(+88, 0, +0)` | Yes | — | `none` | No |
| `70–77` | `idle` | `down` | `(-30, 0, +0)` | `(+88, 0, +0)` | Yes | — | `none` | No |

## B Button (High Damage `66%–100%`) — Rotating Spinebuster

Explosive Arn Anderson-inspired waist-level lift (`z=36`, visibly shorter than Powerbomb), zero inversion, coordinated 180° lateral rotation arc (`dy` up to `10 px`), and flat horizontal back-first drive (`t=39`) with clean standing withdrawal (NO automatic pin).

- **End Tick:** `66` (1.10 s @ 60 Hz)
- **Primary Impact Tick:** `39` | **Release Tick:** `None`
- **Audio Cue Schedule:** `t=4` `grab`, `t=10` `lift`, `t=22` `whiff`, `t=39` `slam_heavy`, `t=42` `bounce`
- **Final Gameplay States:** Attacker -> `idle`, Defender -> `down`

| Ticks | Attacker Pose | Defender Pose | Atk `(F, U, L)` | Def `(F, U, L)` | Atk Front | Contact Anchor | Grip | Trail |
|---|---|---|---|---|---:|---|---|---:|
| `00–02` | `grapple_lock` | `grapple_lock` | `(-30, 0, +0)` | `(+30, 0, +0)` | Yes | — | `collar` | No |
| `03–05` | `hg_sb_squat` | `grapple_lock` | `(-22, 0, +0)` | `(+22, 0, +0)` | Yes | `upper_hand->waist` | `waist` | No |
| `06–08` | `hg_sb_squat` | `vic_facelocked` | `(-18, 0, +0)` | `(+18, 0, +0)` | Yes | `upper_hand->waist` | `waist` | No |
| `09–11` | `hg_sb_carry` | `hg_vic_sb_air` | `(-14, 0, +2)` | `(+16, 22, -2)` | No | — | `cradle` | No |
| `12–14` | `hg_sb_carry` | `hg_vic_sb_air` | `(-10, 0, +4)` | `(+18, 34, -4)` | No | — | `cradle` | No |
| `15–17` | `hg_sb_pivot_1` | `hg_vic_sb_turn_1` | `(-6, 0, +8)` | `(+20, 34, -8)` | No | — | `cradle` | No |
| `18–20` | `hg_sb_turn_34` | `hg_vic_sb_turn_1` | `(-2, 0, +10)` | `(+24, 36, -6)` | Yes | — | `cradle` | Yes |
| `21–23` | `hg_sb_turn_34` | `hg_vic_sb_turn_2` | `(+4, 0, +8)` | `(+34, 34, -2)` | Yes | — | `cradle` | Yes |
| `24–26` | `hg_sb_drive_low` | `hg_vic_sb_turn_2` | `(+8, 0, +4)` | `(+46, 28, +2)` | Yes | — | `waist` | Yes |
| `27–29` | `hg_sb_drive_low` | `hg_vic_sb_desc` | `(+10, 0, +2)` | `(+56, 22, +2)` | Yes | — | `waist` | Yes |
| `30–32` | `hg_sb_drive_low` | `hg_vic_sb_desc` | `(+12, 0, +0)` | `(+64, 15, +0)` | Yes | — | `waist` | Yes |
| `33–35` | `hg_sb_drive_low` | `hg_vic_sb_desc` | `(+12, 0, +0)` | `(+72, 9, +0)` | Yes | — | `none` | Yes |
| `36–38` | `hg_sb_impact_low` | `hg_vic_sb_pre_imp` | `(+12, 0, +0)` | `(+76, 4, +0)` | Yes | — | `none` | Yes |
| `39–40` | `hg_sb_impact_low` | `hg_vic_sb_impact` | `(+10, 0, +0)` | `(+78, 0, +0)` | Yes | — | `none` | No |
| `41–43` | `hg_sb_impact_low` | `vic_mat_bounce` | `(+6, 0, +0)` | `(+82, 9, +0)` | Yes | — | `none` | No |
| `44–47` | `hg_sb_withdraw` | `down` | `(-2, 0, +0)` | `(+86, 0, +0)` | Yes | — | `none` | No |
| `48–52` | `hg_sb_withdraw` | `down` | `(-10, 0, +0)` | `(+86, 0, +0)` | Yes | — | `none` | No |
| `53–58` | `grapple_lock` | `down` | `(-18, 0, +0)` | `(+86, 0, +0)` | Yes | — | `none` | No |
| `59–65` | `idle` | `down` | `(-22, 0, +0)` | `(+86, 0, +0)` | Yes | — | `none` | No |

## X Button (High Damage `66%–100%`) — Swinging Neckbreaker

Fast, fluid low-elevation rotational snap (`z<=14`). Attacker keeps arm wrapped around defender's neck/head through the side-by-side pivot, drops simultaneously into a diagonal back/shoulder slam (`t=32`), and rolls smoothly to knees (`getup_knee -> getup_push -> getup_rise -> idle`).

- **End Tick:** `60` (1.00 s @ 60 Hz)
- **Primary Impact Tick:** `32` | **Release Tick:** `None`
- **Audio Cue Schedule:** `t=4` `grab`, `t=15` `whiff`, `t=32` `slam_heavy`, `t=35` `mat`
- **Final Gameplay States:** Attacker -> `idle`, Defender -> `down`

| Ticks | Attacker Pose | Defender Pose | Atk `(F, U, L)` | Def `(F, U, L)` | Atk Front | Contact Anchor | Grip | Trail |
|---|---|---|---|---|---:|---|---|---:|
| `00–02` | `grapple_lock` | `grapple_lock` | `(-30, 0, +0)` | `(+30, 0, +0)` | Yes | — | `collar` | No |
| `03–05` | `hg_nb_hold` | `mg_vic_hb_held` | `(-24, 0, +0)` | `(+24, 0, +0)` | Yes | `neck_hold->head` | `facelock` | No |
| `06–08` | `hg_nb_pivot` | `hg_vic_nb_turn_1` | `(-20, 0, -4)` | `(+20, 0, +4)` | Yes | — | `facelock` | No |
| `09–11` | `hg_nb_pivot` | `hg_vic_nb_turn_1` | `(-14, 0, -8)` | `(+14, 0, +8)` | Yes | — | `facelock` | No |
| `12–14` | `hg_nb_swing_turn` | `hg_vic_nb_turn_2` | `(-10, 0, -6)` | `(+10, 0, +8)` | No | — | `facelock` | No |
| `15–17` | `hg_nb_swing_turn` | `hg_vic_nb_turn_2` | `(-16, 0, -2)` | `(+18, 4, +6)` | No | — | `facelock` | No |
| `18–20` | `hg_nb_fall_diag` | `hg_vic_nb_turn_2` | `(-24, 4, +0)` | `(+26, 8, +4)` | No | — | `facelock` | Yes |
| `21–23` | `hg_nb_fall_diag` | `hg_vic_nb_fall_diag` | `(-32, 8, +0)` | `(+34, 14, +2)` | Yes | — | `facelock` | Yes |
| `24–26` | `hg_nb_fall_diag` | `hg_vic_nb_fall_diag` | `(-40, 6, +0)` | `(+42, 12, +0)` | Yes | — | `facelock` | Yes |
| `27–29` | `hg_nb_fall_diag` | `hg_vic_nb_fall_diag` | `(-46, 2, +0)` | `(+48, 7, +0)` | Yes | — | `facelock` | Yes |
| `30–31` | `hg_nb_land_side` | `hg_vic_nb_pre_imp` | `(-50, 0, +0)` | `(+52, 3, +0)` | Yes | — | `none` | Yes |
| `32–33` | `hg_nb_land_side` | `hg_vic_nb_impact` | `(-52, 0, +0)` | `(+56, 0, +0)` | Yes | — | `none` | No |
| `34–36` | `hg_nb_land_side` | `vic_mat_bounce` | `(-54, 0, +0)` | `(+62, 8, +0)` | Yes | — | `none` | No |
| `37–40` | `hg_nb_roll_recover` | `down` | `(-56, 0, +0)` | `(+66, 0, +0)` | Yes | — | `none` | No |
| `41–44` | `getup_knee` | `down` | `(-56, 0, +0)` | `(+66, 0, +0)` | Yes | — | `none` | No |
| `45–49` | `getup_push` | `down` | `(-52, 0, +0)` | `(+66, 0, +0)` | Yes | — | `none` | No |
| `50–54` | `getup_rise` | `down` | `(-48, 0, +0)` | `(+66, 0, +0)` | Yes | — | `none` | No |
| `55–59` | `idle` | `down` | `(-46, 0, +0)` | `(+66, 0, +0)` | Yes | — | `none` | No |

## Y Button (All Damage Tiers `0%–100%`) — Shared Irish Whip

Exact single shared timeline across Low, Medium, and High damage tiers — zero duplication, bit-for-bit identical pull, pivot, release (`t=18`), and rope-run launch velocity.

- **End Tick:** `26` (0.43 s @ 60 Hz)
- **Primary Impact Tick:** `None` | **Release Tick:** `18`
- **Audio Cue Schedule:** `t=3` `grab`, `t=14` `whiff`
- **Final Gameplay States:** Attacker -> `idle`, Defender -> `rope_run`

| Ticks | Attacker Pose | Defender Pose | Atk `(F, U, L)` | Def `(F, U, L)` | Atk Front | Contact Anchor | Grip | Trail |
|---|---|---|---|---|---:|---|---|---:|
| `00–02` | `grapple_lock` | `grapple_lock` | `(-30, 0, +0)` | `(+30, 0, +0)` | Yes | — | `collar` | No |
| `03–05` | `fg_whip_wrist` | `grapple_lock` | `(-26, 0, +0)` | `(+22, 0, +0)` | Yes | `wrist->wrist` | `wrist` | No |
| `06–08` | `whip_pull` | `fg_vic_whip_turn` | `(-28, 0, +0)` | `(+14, 0, +0)` | Yes | `wrist->wrist` | `wrist` | No |
| `09–11` | `whip_pull` | `fg_vic_whip_turn` | `(-18, 0, +0)` | `(+28, 0, +0)` | No | `wrist->wrist` | `wrist` | No |
| `12–14` | `whip_hurl` | `fg_vic_whip_turn` | `(-8, 0, +0)` | `(+52, 0, +0)` | Yes | `wrist->wrist` | `wrist` | Yes |
| `15–17` | `whip_hurl` | `fg_vic_whip_turn` | `(-4, 0, +0)` | `(+74, 0, +0)` | Yes | — | `none` | Yes |
| `18–20` | `whip_hurl` | `run` | `(-6, 0, +0)` | `(+96, 0, +0)` | Yes | — | `none` | No |
| `21–23` | `grapple_reach` | `run` | `(-12, 0, +0)` | `(+96, 0, +0)` | Yes | — | `none` | No |
| `24–25` | `idle` | `run` | `(-16, 0, +0)` | `(+96, 0, +0)` | Yes | — | `none` | No |
