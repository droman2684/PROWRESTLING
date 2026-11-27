# Pack 04 Production Package — Rear Waistlock & Technical Suplexes (Moves 16–20)

**Target Engine:** Front Page Sports: Pro Wrestling (60 Hz Fixed-Timestep 32-Bit Arcade Engine)  
**Included Moves:** 16. `"GERMAN SUPLEX"` · 17. `"BELLY-TO-BELLY SUPLEX"` · 18. `"BACK DROP"` *(v2 Upgrade)* · 19. `"RUSSIAN LEG SWEEP"` · 20. `"FULL NELSON SLAM"`  
**Hard Constraints Verified:**
- `CACHE_VERSION == 26` untouched; zero modifications to shipped baseline PNGs in `assets/`.
- `len(ROSTER) == 25`, `len(ROSTER_BY_ID) == 25`, and `CLASSIC` 4-tier grapple boundaries untouched.
- Exact Move IDs enforced (`"GERMAN SUPLEX"`, `"BELLY-TO-BELLY SUPLEX"` — never bare `"BELLY-TO-BELLY"`, `"BACK DROP"`, `"RUSSIAN LEG SWEEP"`, `"FULL NELSON SLAM"`).
- Isolated sidecar cache path: `assets/cache_32bit/p04_v2/p04v2_<id>.json` (`PACK04_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack04_rear_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (44 active poses + 4 reserved empty `#FF00FF` cells `p04_pad_r5c4`..`p04_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background, zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, strictly **one standalone single wrestler per cell**.
- **Reused Baseline/v2 Poses:** `idle`, `grapple_lock`, `grapple_waistlock`, `vic_mat_bounce`, `down`, `getup_knee`, `getup_push`.

### 6 × 8 Cell Map (`48` Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `germ_waistlock` | `germ_arch_1` | `germ_arch_2` | `germ_bridge` | `germ_release` | `vic_germ_trapped` | `vic_germ_air_1` | `vic_germ_inv` |
| **R1 (`08–15`)** | `vic_germ_spike` | `b2b_clasp` | `b2b_arch` | `b2b_release` | `b2b_land` | `vic_b2b_hugged` | `vic_b2b_launch` | `vic_b2b_flip` |
| **R2 (`16–23`)** | `vic_b2b_impact` | `bdrop_duck` | `bdrop_hoist` | `bdrop_fall` | `bdrop_impact` | `vic_bdrop_lock` | `vic_bdrop_high` | `vic_bdrop_desc` |
| **R3 (`24–31`)** | `vic_bdrop_impact` | `rls_hook` | `rls_sweep` | `rls_land` | `vic_rls_hooked` | `vic_rls_fall` | `vic_rls_impact` | `fn_lock` |
| **R4 (`32–39`)** | `fn_lift` | `fn_whip` | `fn_release` | `vic_fn_trapped` | `vic_fn_dangling` | `vic_fn_desc` | `vic_fn_impact` | `germ_bridge_hold` |
| **R5 (`40–47`)** | `b2b_catch_brace` | `bdrop_hip_set` | `rls_leg_trip` | `fn_shake_strain` | `p04_pad_r5c4` *(Empty)* | `p04_pad_r5c5` *(Empty)* | `p04_pad_r5c6` *(Empty)* | `p04_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Synchronized Tick Timelines & Tuning (`0–100` Damage Scale)

- **Move 16 — `"GERMAN SUPLEX"` (`62t`, impact `t=28`, bounce `t=33`, `idle`/`down`):** `5.0` release / `5.4` bridging master (`* (0.55*power + 0.45*speed)`), `head: +8.0`, `+11` (`+13` bridge) momentum; `germ_bridge`/`germ_bridge_hold` for `TECHNICAL_BRIDGE_MASTERS` vs `germ_release` (extra `-16px` launch) for powerhouses/brawlers.
- **Move 17 — `"BELLY-TO-BELLY SUPLEX"` (`56t`, impact `t=32`, bounce `t=36`, `idle`/`down`):** `4.7` grapple / `5.3` running counter (`* power * 1.08` if `super_heavy`), `torso: +7.0`, `+9` momentum; uses `b2b_catch_brace` on running intercept ticks `0..10`.
- **Move 18 — `"BACK DROP"` v2 (`52t`, impact `t=32`, bounce `t=36`, `idle`/`down`):** `3.6 * power`, `torso: +6.0`, `+7` momentum (preserves Royal Rumble move gate!).
- **Move 19 — `"RUSSIAN LEG SWEEP"` (`48t`, impact `t=24`, bounce `t=30`, `idle`/`down`):** `4.0 * (0.60*speed + 0.40*power)`, `head: +5.5` + `legs: +3.0`, `+8` momentum.
- **Move 20 — `"FULL NELSON SLAM"` (`60t`, impact `t=38`, bounce `t=42`, `idle`/`down`):** `5.6 * power * (1.10 if heavy/super_heavy)`, `torso: +7.5` + `head: +2.0`, `+11` momentum; dominant upright finish.
