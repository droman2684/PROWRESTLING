# Pack 07 Production Package — Heel Dirty Tactics & Tag Team Double Teams (Moves 31–35)

**Target Engine:** Front Page Sports: Pro Wrestling (`Python 3.13` + `pygame-ce==2.5.8`, `640×360` native 32-bit arcade framebuffer upscaled 2× to `1280×720`, fixed `60 Hz` deterministic simulation, 25 playable legends)

**Included Moves:** 31. `"LOW BLOW"` (`is_foul=True`) · 32. `"EYE RAKE"` *(60 Hz v2 Upgrade, `is_foul=True`, `defender_end_state="hit"`)* · 33. `"HAIR-PULL MAT SLAM"` · 34. `"DOUBLE CLOTHESLINE"` *(3-Actor Tag Double-Team)* · 35. `"HART ATTACK"` *(3-Actor Tag Finisher)*

**Hard Invariants Verified:**
- `CACHE_VERSION == 26` untouched; 330/330 shipped baseline PNGs in `assets/` untouched.
- `len(ROSTER) == 25` and `len(ROSTER_BY_ID) == 25` untouched.
- All 5 Pack 07 moves registered in `ROYAL_RUMBLE_STANDARD_MOVES`, `MOVE_DEFS`, `MOVE_RR_CADENCE`, and `PAIRED_MOVE_SPECS`.
- `"EYE RAKE"` preserves `attacker_end_state == "idle"`, `defender_end_state == "hit"` (`victim_knockdown = False`), and Sprint 2 `is_foul` Ref-watched 2-strike DQ + `dirty_heel` bonus.
- `CLASSIC` 4-tier grapple loadouts and all 8 test-locked Front/Rear `SIGNATURE` slots untouched.
- Isolated sidecar cache path: `assets/cache_32bit/p07_v2/p07v2_<id>.json` (`PACK07_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack07_heel_tag_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (44 active poses + 4 reserved empty `#FF00FF` cells `p07_pad_r5c4`..`p07_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background, zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, `angle == 0`, strictly **one standalone single wrestler per cell**.

### 6 × 8 Cell Map (`44` Active + `4` Reserved Empty Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `lblow_drop` | `lblow_strike` | `lblow_smirk` | `vic_lblow_jolt` | `vic_lblow_kneel` | `erake_wind` | `erake_swipe` | `erake_laugh` |
| **R1 (`08–15`)** | `vic_erake_flinch` | `vic_blinded_1` | `vic_blinded_2` | `hairslam_grab` | `hairslam_whip` | `hairslam_finish` | `vic_hair_yank` | `vic_hair_arc` |
| **R2 (`16–23`)** | `dt_sync_prep` | `dt_twin_lariat` | `dt_step_back` | `vic_dt_trapped` | `hart_bearhug` | `hart_fly_lariat` | `hart_hit` | `hart_release` |
| **R3 (`24–31`)** | `vic_hart_held` | `vic_hart_whip_flip` | `lblow_mule_kick` | `lblow_dust_hands` | `vic_lblow_crumple` | `erake_thumb_jab` | `vic_blinded_grope` | `hairslam_back_rake` |
| **R4 (`32–39`)** | `hairslam_strut` | `vic_hair_mat_slap` | `dt_apron_reach` | `dt_double_flex` | `vic_dt_launch` | `hart_bearhug_lift` | `hart_lariat_wind` | `hart_cover_ready` |
| **R5 (`40–47`)** | `hart_partner_exit` | `vic_hart_neck_snap` | `erake_ref_plead` | `lblow_ref_peek` | `p07_pad_r5c4` *(Empty)* | `p07_pad_r5c5` *(Empty)* | `p07_pad_r5c6` *(Empty)* | `p07_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Timelines & Combat Tuning (`0–100` Match Scale)

- **Move 31 — `"LOW BLOW"` (`34t`, impact `t=16`, `is_foul=True`, `idle`/`down`):** `4.2 * power`, `torso: +6.0`, Atk `+10` (`+16` w/ `dirty_heel` unseen), Def `-14`, Ref 2-strike DQ check + `"grapple_foul"` commentary.
- **Move 32 — `"EYE RAKE"` v2 (`36t`, impact `t=17`, `is_foul=True`, `idle`/`hit`):** `2.8 * speed`, `head: +4.0`, Atk `+8` (`+12` w/ `dirty_heel` unseen), Def `-6`, non-knockdown blinded stumble (`victim_knockdown=False`) + Ref 2-strike DQ check.
- **Move 33 — `"HAIR-PULL MAT SLAM"` (`44t`, impact `t=22`, bounce `t=28`, `idle`/`down`):** `3.8 * (0.55*power + 0.45*speed)`, `head: +5.0` + `torso: +3.5`, `+8` mom, `crowd_boo` + `atmosphere.add_heat(8.0)`, mat bounce `82.0`.
- **Move 34 — `"DOUBLE CLOTHESLINE"` (`46t`, impact `t=22`, bounce `t=28`, 3-actor Tag Double-Team):** `5.8 * 0.5*(legal.power + partner.power)`, `torso: +7.5` + `head: +6.5`, `+14` Team Momentum (`+10` Legal / `+4` Partner), partner steps in from apron and returns cleanly to `role="apron"` at end tick, mat bounce `120.0`.
- **Move 35 — `"HART ATTACK"` (`74t`, impact `t=42`, bounce `t=49`, 3-actor Tag Finisher at `>= 75%` Legal Mom):** `8.2 * (0.55*legal.power + 0.45*partner.power)`, `head: +12.0`, consumes `50.0` Legal momentum, increments `telemetry.finishers_hit`, `finisher_stun_timer = 7.5s`, `atmosphere.add_heat(26.0)`, `queue_replay("TAG TEAM FINISHER!!")`, mat bounce `148.0`.
