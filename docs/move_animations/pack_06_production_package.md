# Pack 06 Production Package — Corner Turnbuckle & Top-Rope High-Flying (Moves 26–30)

**Target Engine:** Front Page Sports: Pro Wrestling (`Python 3.13` + `pygame-ce==2.5.8`, `640×360` native 32-bit arcade framebuffer upscaled 2× to `1280×720`, fixed `60 Hz` deterministic simulation, 25 playable legends)

**Included Moves:** 26. `"CORNER 10-PUNCH"` · 27. `"STINGER SPLASH"` *(with `super_heavy` `"CORNER AVALANCHE"` branch)* · 28. `"SUPERPLEX"` · 29. `"FLYING CROSSBODY"` (`dive_variant="crossbody"`) · 30. `"FROG SPLASH"` (`dive_variant="frog_splash"`)

**Hard Invariants Verified:**
- `CACHE_VERSION == 26` untouched; 330/330 shipped baseline PNGs in `assets/` untouched.
- `len(ROSTER) == 25` and `len(ROSTER_BY_ID) == 25` untouched.
- Sprint 2 weight-class aerial gating preserved: super-heavyweights (`yokozuna`, `earthquake`, `nash`, `sid`) NEVER perform `can_use_dropkick`, `can_use_springboard`, `"SUPERPLEX"`, `"FLYING CROSSBODY"`, or `"FROG SPLASH"`, and `turnbuckle_perch_z("super_heavy") == 58.0` vs `96.0` remains untouched.
- Genesis `try_midair_catch` (`0x00536E` Mid-Air Dive Catch -> Instant Body Slam) preserved intact.
- `CLASSIC` 4-tier grapple loadouts and all 8 test-locked Front/Rear `SIGNATURE` slots untouched.
- Isolated sidecar cache path: `assets/cache_32bit/p06_v2/p06v2_<id>.json` (`PACK06_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack06_aerial_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (44 active poses + 4 reserved empty `#FF00FF` cells `p06_pad_r5c4`..`p06_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background, zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, `angle == 0`, strictly **one standalone single wrestler per cell**.
- **Reused Baseline/v1–v5 Poses:** `idle`, `run`, `climb_l`, `climb_r`, `top_rope_ready`, `corner_stun`, `dive_launch`, `dive_apex`, `dive_drop`, `pin_cover`, `fall`, `down`, `vic_mat_bounce`, `getup_elbow`, `getup_knee`, `getup_push`.

### 6 × 8 Cell Map (`44` Active + `4` Reserved Empty Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `c10_climb` | `c10_wind` | `c10_punch` | `c10_hop_off` | `vic_c10_hit_1` | `vic_c10_hit_2` | `csplash_leap` | `csplash_impact` |
| **R1 (`08–15`)** | `csplash_land` | `vic_csplash_squash` | `cavalanche_charge` | `cavalanche_crush` | `splex_hoist` | `splex_lock_top` | `splex_arc_1` | `splex_arc_2` |
| **R2 (`16–23`)** | `splex_impact` | `vic_splex_perch` | `vic_splex_lock_top` | `vic_splex_inv_1` | `vic_splex_inv_2` | `vic_splex_impact` | `xbody_launch` | `xbody_soar` |
| **R3 (`24–31`)** | `xbody_impact` | `vic_brace` | `vic_xbody_caught` | `frog_launch` | `frog_tuck` | `frog_extend` | `frog_impact` | `frog_bounce` |
| **R4 (`32–39`)** | `c10_punch_alt` | `c10_fist_pump` | `vic_c10_slump` | `vic_csplash_rebound` | `splex_step_up` | `vic_splex_dazed_top` | `xbody_roll_cover` | `vic_xbody_flatten` |
| **R5 (`40–47`)** | `frog_apex_spread` | `frog_rib_clutch` | `vic_frog_flattened` | `csplash_backpedal` | `p06_pad_r5c4` *(Empty)* | `p06_pad_r5c5` *(Empty)* | `p06_pad_r5c6` *(Empty)* | `p06_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Timelines & Combat Tuning (`0–100` Match Scale)

- **Move 26 — `"CORNER 10-PUNCH"` (`86t`, `multi_impact_ticks=[18, 28, 38, 48, 58]`):** `1.0 × 5` (`5.0` total), `head: +9.0`, `+16.0` momentum, escalating `"1!".."5!"` callouts + `crowd_pop` (`0.40 -> 0.90`); `cruiser`/`heavy` faces & tweeners.
- **Move 27 — `"STINGER SPLASH"` / `"CORNER AVALANCHE"` (`48t`, impact `t=22`, bounce `t=42`):** `5.2` (`* 1.12` for `super_heavy` Avalanche at `z=14` vs `z=42`), `torso: +9.0`, `+10.0` momentum, `corner_crash` + `slam_heavy`, corner rope whip, mat bounce `125.0`.
- **Move 28 — `"SUPERPLEX"` (`96t`, impact `t=68`, bounce `t=74`, peak `z=132`):** `7.2` to defender + `2.2` attacker self-sell (capped at `98.0`), `torso: +11.0`, `+14.0` momentum, `atmosphere.add_heat(28.0)`, `queue_replay("TOP-ROPE SUPERPLEX!!")`, mat bounce `155.0`; `cruiser` & `heavy` only.
- **Move 29 — `"FLYING CROSSBODY"` (`44t`, impact `t=25`, bounce `t=34`, `dive_variant="crossbody"`):** `4.8 * (0.60*speed + 0.40*power)`, `torso: +7.5`, `+9.0` momentum, mat bounce `108.0`; preserves Genesis `try_midair_catch` counterability!
- **Move 30 — `"FROG SPLASH"` (`50t`, impact `t=32`, bounce `t=36`, peak `z=134`, `dive_variant="frog_splash"`):** `6.4 * (0.55*speed + 0.45*power)`, `torso: +9.5`, `+12.0` momentum, `frog_bounce` rib-clutch recoil, extends `down_duration` (`+0.55s` capped), mat bounce `135.0`.
