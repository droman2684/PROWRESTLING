# Pack 02 Production Package — Running, Rebound & Counter Attacks (Moves 6–10)

**Target Engine:** Front Page Sports: Pro Wrestling (60 Hz Fixed-Timestep 32-Bit Arcade Engine)  
**Included Moves:** 6. Standing/Running Big Boot · 7. Flying Dropkick v2 · 8. Shoulder Block / Running Tackle · 9. Running Bulldog · 10. Lou Thesz Press & Mounted Punches  
**Hard Constraints Verified:**
- `CACHE_VERSION == 26` untouched; zero modifications to existing baseline PNGs in `assets/`.
- `len(ROSTER) == 25`, `len(ROSTER_BY_ID) == 25`, and `CLASSIC` 4-tier grapple boundaries untouched.
- Additive sidecar cache path: `assets/cache_32bit/p02_v2/p02v2_<id>.json` (`PACK02_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack02_running_v2.png`)

### Canvas & Slicing Specification
- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), sliced into **6 Rows × 8 Columns = 48 uniform `128×128` cells** (row-major index `00` to `47`, `x = (idx % 8) * 128`, `y = (idx // 8) * 128`).
- **Chroma & Baseline Rules:** Solid flat `#FF00FF` pure magenta background (`_key_out_chroma_magenta_global`), zero grid lines, zero text labels, zero ground shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline height, and strictly **one isolated wrestler per cell** (zero merged/paired bodies).
- **Sidecar Cache Path:** `assets/cache_32bit/p02_v2/p02v2_<id>.json` with `PACK02_V2_CACHE_VERSION = 1`.
- **Shipped Pose Reuse (Zero Duplication):** Reuses `idle`, `run`, `rope_run`, `fall`, `down`, `vic_mat_bounce`, `getup_knee`, `getup_push`, and `cg_vic_f5_prone` directly from the base/v2 cache so all **44 bespoke Pack 02 frames** fit cleanly inside 48 cells with 4 reserved empty `#FF00FF` slots (`p02_pad_r5c4`..`p02_pad_r5c7`).

### 6 × 8 Cell Map (`48` Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `00`: `bigboot_chamber` | `01`: `bigboot_extend` | `02`: `bigboot_hold` | `03`: `bigboot_land` | `04`: `vic_boot_jaw` | `05`: `vic_boot_flyback` | `06`: `shblock_tuck` | `07`: `shblock_drive` |
| **R1 (`08–15`)** | `08`: `shblock_brake` | `09`: `vic_chest_impact` | `10`: `vic_armor_recoil` | `11`: `dk_launch` | `12`: `dk_extend_1` | `13`: `dk_extend_2` | `14`: `dk_land_back` | `15`: `dk_roll_up` |
| **R2 (`16–23`)** | `16`: `vic_chest_blast` | `17`: `bdog_grab` | `18`: `bdog_run_1` | `19`: `bdog_run_2` | `20`: `bdog_leap` | `21`: `bdog_sit_impact` | `22`: `vic_bdog_bend` | `23`: `vic_bdog_drag` |
| **R3 (`24–31`)** | `24`: `vic_bdog_air` | `25`: `vic_bdog_faceplant` | `26`: `thesz_leap` | `27`: `thesz_mount` | `28`: `thesz_punch_l` | `29`: `thesz_punch_r` | `30`: `vic_thesz_caught` | `31`: `vic_thesz_pinned` |
| **R4 (`32–39`)** | `32`: `vic_thesz_hit_l` | `33`: `vic_thesz_hit_r` | `34`: `bigboot_chamber_alt` | `35`: `dk_apex_hold` | `36`: `shblock_rebound_stagger` | `37`: `bdog_headlock_clinch` | `38`: `thesz_mount_posture` | `39`: `thesz_popup_fist` |
| **R5 (`40–47`)** | `40`: `vic_boot_stumble` | `41`: `vic_dk_crumple` | `42`: `vic_bdog_skid` | `43`: `vic_thesz_cover` | `44`: `p02_pad_r5c4` *(Reserved)* | `45`: `p02_pad_r5c5` *(Reserved)* | `46`: `p02_pad_r5c6` *(Reserved)* | `47`: `p02_pad_r5c7` *(Reserved)* |

---

## 2. 60 Hz Synchronized Tick Timelines (`src/grapple_moves_v2.py`)

All coordinates follow **`(F, U, L)`** where `F` = forward offset, `U` = vertical lift (`Z`), and `L` = lateral depth (`Y`).

- **Move 6 — Standing / Running Big Boot (`28 ticks` / `0.47s`):** Primary impact `t = 9`, `4.4` standing / `5.2` running dmg (`* power * 1.06 if super_heavy`), `head: +7.0`, knockdown (`fall` -> `down`).
- **Move 7 — Flying Dropkick v2 (`38 ticks` / `0.63s`):** Primary impact `t = 9`, `4.6` dmg (`* (0.65*speed + 0.35*power)`), `torso: +6.0`, knockdown (`fall` -> `down`), gated off for `super_heavy`.
- **Move 8 — Shoulder Block / Running Tackle (`26 ticks` / `0.43s`):** Primary impact `t = 8`, `3.4` standard / `5.0` `super_heavy` win, `torso: +4.5`, with `resolve_shoulder_block_clash` armor bounce (`shblock_rebound_stagger` + `vic_armor_recoil`) and mutual `double_knockdown`.
- **Move 9 — Running Bulldog (`52 ticks` / `0.87s`):** Primary impact `t = 30`, bounce `t = 34`, `5.4` dmg (`* (0.55*speed + 0.45*power)`), `head: +7.5`, `+9` momentum, `down_prone = True` (`cg_vic_f5_prone`), mat bounce `115.0`.
- **Move 10 — Lou Thesz Press & Mounted Punches (`74 ticks` / `1.23s`):** Tackle slam `t = 12` (`1.8` dmg, `torso: +2.0`) + 3 rapid mounted punches `t = 18 / 28 / 38` (`1.5 * 3 = 4.5` dmg, `head: +8.5` total), `+14` momentum, `crowd_pop(0.70)` at `t = 38`, `"comeback"` commentary trigger (comeback priority when `damage >= 55.0` and `momentum >= 55.0`).
