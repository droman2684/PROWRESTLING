# Pack 05 Production Package — Ground Attacks & Classic Submissions (Moves 21–25)

**Target Engine:** Front Page Sports: Pro Wrestling (`Python 3.13` + `pygame-ce==2.5.8`, `640×360` native 32-bit arcade framebuffer upscaled 2× to `1280×720`, fixed `60 Hz` deterministic simulation, 25 playable legends)

**Included Moves:** 21. `"LEG DROP"` (`state="leg_drop"`) · 22. `"FIST DROP"` (`state="fist_drop"`) · 23. `"BOSTON CRAB"` (`is_midmatch_sub=True`) · 24. `"CAMEL CLUTCH"` (`is_midmatch_sub=True`) · 25. `"ABDOMINAL STRETCH"` (`is_midmatch_sub=True`, with Dirty Heel Rope-Grab variant)

**Hard Invariants Verified:**
- `CACHE_VERSION == 26` untouched; 330/330 shipped baseline PNGs in `assets/` untouched.
- `len(ROSTER) == 25` and `len(ROSTER_BY_ID) == 25` untouched.
- Existing ground attacks `elbow_drop` (`z=84`), `knee_drop` (`z=44`), `stomp`, and `down_roll` (`dy=+47px`) untouched; `"LEG DROP"` strictly distinct from Hogan's `"ATOMIC LEG DROP"`.
- Existing finisher submissions (`"SHARPSHOOTER"`, `"FIGURE-FOUR"`, `"SLEEPER HOLD"`, `"MILLION DOLLAR DREAM"`, `"TORTURE RACK"`) untouched; Pack 05 holds run with `is_midmatch_sub=True` (never consume `momentum == 100`, never increment `telemetry.finishers_hit`).
- All 8 test-locked Front/Rear `SIGNATURE` slots and `CLASSIC` 4-tier grapple boundaries untouched.
- Isolated sidecar cache path: `assets/cache_32bit/p05_v2/p05v2_<id>.json` (`PACK05_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack05_ground_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (44 active poses + 4 reserved empty `#FF00FF` cells `p05_pad_r5c4`..`p05_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background, zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, `angle == 0`, strictly **one standalone single wrestler per cell**.
- **Reused Baseline/v1–v4 Poses:** `idle`, `down`, `vic_mat_bounce`, `getup_push`, `getup_knee`, `getup_rise`, `hit_stagger`, `fall`, `cg_vic_f5_prone`, `hiptoss_hurl`, `grapple_lock`, `grapple_waistlock`.

### 6 × 8 Cell Map (`44` Active + `4` Reserved Empty Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `legdrop_jump` | `legdrop_apex` | `legdrop_land` | `fdrop_windup` | `fdrop_leap` | `fdrop_impact` | `crab_grab` | `crab_stepover` |
| **R1 (`08–15`)** | `crab_sit_1` | `crab_sit_2` | `vic_crab_turn` | `vic_crab_prone` | `vic_crab_arch_1` | `vic_crab_arch_2` | `vic_crab_crawl` | `clutch_mount` |
| **R2 (`16–23`)** | `clutch_lock` | `clutch_pull_1` | `clutch_pull_2` | `vic_clutch_lift` | `vic_clutch_strain_1` | `vic_clutch_strain_2` | `ab_enter` | `ab_lock` |
| **R3 (`24–31`)** | `ab_wrench` | `ab_rope_cheat` | `vic_ab_caught` | `vic_ab_stretch` | `vic_ab_strain_1` | `vic_ab_strain_2` | `legdrop_run_hop` | `legdrop_sit_bounce` |
| **R4 (`32–39`)** | `fdrop_taunt_shake` | `fdrop_kneel_follow` | `crab_ankle_cinch` | `vic_crab_rope_reach` | `clutch_thigh_hook` | `vic_clutch_escape_surge` | `ab_grapevine_set` | `vic_ab_hip_counter` |
| **R5 (`40–47`)** | `crab_single_leg_var` | `clutch_knee_brace` | `ab_ref_glance` | `vic_ab_rope_pull` | `p05_pad_r5c4` *(Empty)* | `p05_pad_r5c5` *(Empty)* | `p05_pad_r5c6` *(Empty)* | `p05_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Ground Drops & Mid-Match Submission Tuning (`0–100` Match Scale)

- **Move 21 — `"LEG DROP"` (`state="leg_drop"`, `44t`, peak `z=46`, impact `t=22`):** `3.2 * (0.55*speed + 0.45*power)`, `head: +5.5`, `+6.0` momentum, extends `down_duration` (`+0.35s` capped), mat bounce `72.0`; `cruiser` & `heavy` only.
- **Move 22 — `"FIST DROP"` (`state="fist_drop"`, `46t`, peak `z=34`, impact `t=25`):** `3.0 * power`, `head: +5.0`, `+10.0` momentum (`+5` base + `+5` showman) + `crowd_pop(0.35)`; universal across all 25 legends.
- **Move 23 — `"BOSTON CRAB"` (`is_midmatch_sub=True`, lock-in `28t` -> 4-cel `7f/cel` loop):** `0.85/sec` (max `4.2`), `legs: +12.0` + `torso: +4.0` over hold, `+8.0` momentum; accelerates Sprint 2 Leg Limp.
- **Move 24 — `"CAMEL CLUTCH"` (`is_midmatch_sub=True`, lock-in `30t` -> 4-cel `8f/cel` loop):** `0.95/sec` (max `4.8`), `torso: +10.0` + `head: +8.0` over hold, `+9.0` momentum, `+18%` lock-in/wear bonus when `victim.down_prone == True`, `crowd_boo` on lock-in.
- **Move 25 — `"ABDOMINAL STRETCH"` (`is_midmatch_sub=True`, lock-in `26t` -> 4-cel `9f/cel` loop):** `0.85/sec` (`1.15/sec` w/ rope cheat), `torso: +11.0` over hold, `+7.0` momentum; Dirty Heel near ropes triggers `ab_rope_cheat` + `rope_cheat` (`+35%` drain + `crowd_boo`) until Referee sees it (`ref_whistle` + clean break + heel warning); escape triggers classic **Hip-Toss Counter** (`2.4` dmg to attacker!).
