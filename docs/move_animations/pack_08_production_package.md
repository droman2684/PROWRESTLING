# Pack 08 Production Package — Flagship Finishers & PPV Spectacles (Moves 36–40)

**Target Engine:** Front Page Sports: Pro Wrestling (`Python 3.13` + `pygame-ce==2.5.8`, `640×360` native 32-bit arcade framebuffer upscaled 2× to `1280×720`, fixed `60 Hz` deterministic simulation, 25 playable legends)

**Included Moves:** 36. `"CHOKESLAM"` · 37. `"TOMBSTONE PILEDRIVER"` · 38. `"STONE COLD STUNNER"` *(60 Hz v2 Upgrade)* · 39. `"SWEET CHIN MUSIC"` *(60 Hz v2 Upgrade)* · 40. `"DIAMOND CUTTER"` *(60 Hz v2 Upgrade)*

**Hard Invariants Verified:**
- `CACHE_VERSION == 26` untouched; 330/330 shipped baseline PNGs in `assets/` untouched.
- `len(ROSTER) == 25` and `len(ROSTER_BY_ID) == 25` untouched.
- `ROYAL_RUMBLE_STANDARD_MOVES` reaches `42` moves (`"CHOKESLAM"` & `"TOMBSTONE PILEDRIVER"` registered in `ROYAL_RUMBLE_STANDARD_MOVES`, `MOVE_DEFS`, `MOVE_RR_CADENCE`, `PAIRED_MOVE_SPECS`, and `MOVE_LIMB_TARGET`).
- Stepped-cel plateau hold rule (`test_royal_rumble_moves_gate.py` line 198): `"STONE COLD STUNNER"`, `"SWEET CHIN MUSIC"`, and `"DIAMOND CUTTER"` each hold `>= 20` plateau ticks (`holds >= 14` across 49 samples, exceeding `holds >= 10`) while preserving their legacy `MOVE_TIMELINES` and `MOVE_RR_CADENCE` entries.
- First-class `tier == "finisher"` parity wired inside `tick_spec` primary impact in `src/match_manager.py`.
- `DEFAULT_TIER_GRAPPLE_LOADOUTS` (`CLASSIC` 4-tier) and all 8 test-locked Front/Rear `SIGNATURE` slots + `OUTSIDER'S EDGE` preserved untouched.
- Isolated sidecar cache path: `assets/cache_32bit/p08_v2/p08v2_<id>.json` (`PACK08_V2_CACHE_VERSION = 1`).

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack08_finishers_v2.png`)

- **Dimensions & Grid:** **1024 × 768** (4:3 landscape), **6 Rows × 8 Columns = 48 uniform `128×128` cells** (`44` active standalone poses + `4` reserved empty `#FF00FF` cells `p08_pad_r5c4`..`p08_pad_r5c7`).
- **Chroma & Baseline:** Solid flat `#FF00FF` pure magenta background (3-pass border de-spill keyer preserves pink/purple attire), zero grid lines/borders/text/shadows, crisp `1px` `#100E16` outline, ~`92px` standing baseline, `angle == 0`, strictly **one standalone single wrestler per cell**.

### 6 × 8 Cell Map (`44` Active + `4` Reserved Empty Cells)

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0 (`00–07`)** | `cslam_grab` | `cslam_glare` | `cslam_lift_mid` | `cslam_apex` | `cslam_drive` | `cslam_impact` | `cslam_stand` | `vic_cslam_choked` |
| **R1 (`08–15`)** | `vic_cslam_kick` | `vic_cslam_air_1` | `vic_cslam_apex` | `vic_cslam_desc` | `vic_cslam_impact` | `tomb_scoop` | `tomb_invert` | `tomb_hold_tall` |
| **R2 (`16–23`)** | `tomb_jump` | `tomb_kneel_impact` | `tomb_release` | `tomb_pin_cross` | `vic_tomb_flip_1` | `vic_tomb_flip_2` | `vic_tomb_inverted` | `vic_tomb_drop` |
| **R3 (`24–31`)** | `vic_tomb_spike` | `vic_tomb_collapse` | `stun_kick` | `stun_pivot_lock` | `stun_drop` | `stun_sit_impact` | `stun_sit_recoil` | `vic_gut_fold` |
| **R4 (`32–39`)** | `vic_stun_hooked` | `vic_stun_snap` | `vic_stun_launch` | `vic_stun_flip` | `scm_stomp_1` | `scm_stomp_2` | `scm_step_turn` | `scm_kick_extend` |
| **R5 (`40–47`)** | `scm_follow` | `scm_exhaust_drop` | `vic_scm_chin_snap` | `vic_scm_limp_air` | `p08_pad_r5c4` *(Empty)* | `p08_pad_r5c5` *(Empty)* | `p08_pad_r5c6` *(Empty)* | `p08_pad_r5c7` *(Empty)* |

---

## 2. 60 Hz Timelines & Combat Tuning (`0–100` Match Scale)

- **Move 36 — `"CHOKESLAM"` (`76t`, impact `t=46`, bounce `t=50`, `idle`/`down`):** `tier="critical"`, `dmg=8.6`, apex `vic_u=112`, `torso: +11.0` & `head: +6.0`, `finisher_stun_timer = 7.0s`, mat bounce `148.0`, eligible `super_heavy` + tall powerhouses (`nash`, `sid`, `yokozuna`, `earthquake`, `hall`, `luger`), Instant Replay `"MONSTER CHOKESLAM!!"`.
- **Move 37 — `"TOMBSTONE PILEDRIVER"` (`84t`, impact `t=46`, bounce `t=52`, `idle`/`down`):** `tier="critical"`, `dmg=9.2`, `head: +14.0`, `finisher_stun_timer = 8.5s`, mat bounce `145.0`, eligible tall `heavy`/`super_heavy` (`sid`, `sting`, `nash`, CAL powerhouses), optional `X` press at `t >= 58` chains into `tomb_pin_cross` pin cover (zero auto-pin!), Instant Replay `"TOMBSTONE PILEDRIVER!!"`.
- **Move 38 — `"STONE COLD STUNNER"` v2 (`64t`, gut-kick `t=8` `1.0` dmg, jawbreaker impact `t=34` `9.5` dmg -> `10.5` total, bounce `t=46`, `idle`/`down`):** `tier="finisher"`, `head: +13.0`, oversell launch `z=52`, `finisher_stun_timer >= 8.0s + limb bonus`, `crowd_pop(1.0)`, Instant Replay `"FINISHER: STONE COLD STUNNER!!"`.
- **Move 39 — `"SWEET CHIN MUSIC"` v2 (`58t`, stomps `t=4`/`t=12`, superkick impact `t=28`, mat collapse `t=44`, `idle`/`down`):** `tier="finisher"`, `kind="superkick"`, `dmg=9.5`, `head: +13.5`, limp ragdoll timber fall (`vic_f -> +96`), exhaustion collapse branch `scm_exhaust_drop` when `stamina < 25` or `damage >= 75`, Instant Replay `"FINISHER: SWEET CHIN MUSIC!!"`.
- **Move 40 — `"DIAMOND CUTTER"` v2 (`54t`, leap `t=4`, mid-air catch `t=13`, faceplant crash `t=32`, bounce `t=38`, `idle`/`down_prone`):** `tier="finisher"`, `dmg=10.0`, `victim_prone=True` (`v.down_prone=True`, renders `cg_vic_f5_prone`), `head: +13.0`, mat bounce `142.0`, `"OUTTA NOWHERE!!"` running/mid-air counter trigger at `momentum >= 100%`, Instant Replay `"FINISHER: DIAMOND CUTTER!!"`.
