# Pack 03 Production Package — Core Classic Grapples & Slams (Moves 11–15)

**Target Engine:** Front Page Sports: Pro Wrestling (60 Hz Fixed-Timestep 32-Bit Arcade Engine)  
**Included Moves:** 11. `"SCOOP POWERSLAM"` · 12. `"SIDEWALK SLAM"` · 13. `"SAMOAN DROP"` · 14. `"SNAP SUPLEX"` · 15. `"ATOMIC DROP"` *(v2 Upgrade)*  
**Hard Constraints Verified:**
- `CACHE_VERSION == 26` untouched; zero modifications to shipped baseline PNGs in `assets/`.
- `len(ROSTER) == 25`, `len(ROSTER_BY_ID) == 25`, and `CLASSIC` 4-tier grapple boundaries untouched.
- Exact Move IDs enforced (`"SCOOP POWERSLAM"` — never bare `"POWERSLAM"`, `"SIDEWALK SLAM"`, `"SAMOAN DROP"`, `"SNAP SUPLEX"`, `"ATOMIC DROP"`).
- Isolated sidecar cache path: `assets/cache_32bit/p03_v2/p03v2_<id>.json` (`PACK03_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack03_grapples_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (44 active poses + 4 reserved empty `#FF00FF` cells `p03_pad_r5c4`..`p03_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background, zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, strictly **one standalone single wrestler per cell**.
- **Reused Baseline/v2 Poses:** `idle`, `grapple_lock`, `vic_facelocked`, `vic_mat_bounce`, `down`, `getup_knee`, `getup_push`, `dizzy_sway_l`.

### 6 × 8 Cell Map (`48` Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `pslam_catch` | `pslam_scoop_low` | `pslam_shoulder_carry` | `pslam_pivot_turn` | `pslam_drive_slam` | `vic_pslam_tuck` | `vic_pslam_perched` | `vic_pslam_whip_arc` |
| **R1 (`08–15`)** | `vic_pslam_mat_crush` | `swslam_waist_hook` | `swslam_side_hoist` | `swslam_apex_hold` | `swslam_sitout_drop` | `vic_swslam_tucked` | `vic_swslam_horiz` | `vic_swslam_impact` |
| **R2 (`16–23`)** | `samoan_fireman_load` | `samoan_carry_stand` | `samoan_leap_back` | `samoan_bridge_land` | `vic_samoan_drape` | `vic_samoan_air_arch` | `vic_samoan_flatten` | `snapsup_front_lock` |
| **R3 (`24–31`)** | `snapsup_whip_lift` | `snapsup_fast_arch` | `snapsup_land_back` | `vic_snapsup_shoot` | `vic_snapsup_whip_apex` | `vic_snapsup_slam` | `atom_rear_waist` | `atom_hoist_up` |
| **R4 (`32–39`)** | `atom_knee_cock` | `atom_knee_spike` | `atom_shove_off` | `vic_atom_hoisted` | `vic_atom_tailbone_hit` | `vic_atom_hop_clutch` | `pslam_strain_hold` | `swslam_pivot_step` |
| **R5 (`40–47`)** | `samoan_step_set` | `snapsup_sit_recovery` | `atom_rear_cinch` | `vic_atom_stumble_fwd` | `p03_pad_r5c4` *(Empty)* | `p03_pad_r5c5` *(Empty)* | `p03_pad_r5c6` *(Empty)* | `p03_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Synchronized Tick Timelines & Tuning (`0–100` Damage Scale)

- **Move 11 — `"SCOOP POWERSLAM"` (`58t`, impact `t=34`, `down`):** `4.8` grapple / `5.5` running counter (`* power * 1.08 if heavy/super_heavy`), `torso: +6.5`, `+9` momentum; `heavy` vs `super_heavy` activates `pslam_strain_hold` (`t=16..23`), `cruiser` vs `super_heavy` blocked by `can_execute_pack03_lift`.
- **Move 12 — `"SIDEWALK SLAM"` (`56t`, impact `t=34`, bounce `t=38`, `down`):** `4.5 * power`, `torso: +6.0`, `+8` momentum.
- **Move 13 — `"SAMOAN DROP"` (`64t`, impact `t=38`, bounce `t=42`, `down`):** `5.2 * power * (1.10 if super_heavy)`, `torso: +7.5`, `head: +1.5`, `+10` momentum; blocked for `cruiser` vs `super_heavy`.
- **Move 14 — `"SNAP SUPLEX"` (`48t`, impact `t=22`, `down`):** `4.2 * (0.55*speed + 0.45*power)`, `head: +4.5`, `torso: +3.5`, `+8` momentum, shortened `7-tick` (`0.117s`) defender reversal window!
- **Move 15 — `"ATOMIC DROP"` v2 (`54t`, impact `t=30`, `defender_end_state="dizzy"`):** `4.4 * (0.60*power + 0.40*speed)`, `legs: +6.5`, `torso: +2.0`, `+9` momentum, non-knockdown `dizzy` stagger!
