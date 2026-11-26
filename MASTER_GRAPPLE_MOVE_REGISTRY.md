# Master Grapple Move Registry (4-Tier: Low / Medium / High / Critical Opponent Damage)

Authoritative registry of the complete **4-Tier Standing Front-Grapple System** (13 distinct standing grapple moves across 4 opponent-damage tiers) implemented in `src/grapple_moves_v2.py`, `src/moves.py`, `src/move_engine.py`, `src/match_manager.py`, `src/main.py`, and `src/sprite_32bit.py`.

## 1. Locked Master Controller Mapping

Move selection is determined exclusively by the **defending wrestler's accumulated damage** (`0.0` to `100.0`, never rounded before threshold comparison) captured into an immutable `MoveSelectionSnapshot` at button acceptance (`src/grapple_moves_v2.py`). Attacker damage never influences tier selection.

| Button | Low Damage (`0% – <33%`) | Medium Damage (`33% – <66%`) | High Damage (`66% – <85%`) | Critical Damage (`85% – 100%`) |
|---|---|---|---|---|
| **A** | **Body Slam** | **Vertical Suplex** | **Powerbomb** | **Razor's Edge** *(crucifix powerbomb)* |
| **B** | **Backbreaker** | **Piledriver** | **Spinebuster** | **Spear** *(short-range front grapple)* |
| **X** | **DDT** | **Headbutt** | **Swinging Neckbreaker** | **F5** *(fireman's carry facebuster)* |
| **Y** | **Irish Whip** | **Irish Whip** *(shared)* | **Irish Whip** *(shared)* | **Irish Whip** *(shared)* |

- **Configurable Thresholds (`DamageTierConfig`):** `medium_threshold = 33.0`, `high_threshold = 66.0`, `critical_threshold = 85.0`, `high_tier_active = True`, `critical_tier_active = True`.
- **Universal Roster Availability:** Razor's Edge, Spear, and F5 are available to all 24 playable wrestlers (both attacker & defender roles). No separate meter, special chord, automatic pin, or automatic victory is added.
- **Human & CPU Parity:** Humans (gamepad & keyboard) and CPU-controlled wrestlers share the exact same `resolve_front_grapple_move()` resolver.

## 2. Complete Move Specification Table (All 13 Distinct Standing Grapple Moves)

| # | Move ID | Tier | Button | Total Ticks (60 Hz) | Duration | Primary Impact / Release | Secondary / Contact Event | Default Damage | Defender Grounded State | Attacker End State | Impact Audio / Callout | Additive Asset Sheet |
|---:|---|---|---|---:|---:|---:|---|---:|---|---|---|---|
| 1 | **BODY SLAM** | LOW (`0–<33%`) | `A` | 54 | 0.90s | Tick `34` | Bounce `38` | `3.4` | Back-down (`down`) | `idle` | `slam` / `call_body_slam` | `*_front_grapple_v2.png` (18p) |
| 2 | **BACKBREAKER** | LOW (`0–<33%`) | `B` | 65 | 1.08s | Tick `34` (knee) | Mat drop `49` (0 dmg) | `4.0` | Back-down (`down`) | `idle` | `slam_heavy` / `mat` | `*_front_grapple_v2.png` (18p) |
| 3 | **DDT** | LOW (`0–<33%`) | `X` | 67 | 1.12s | Tick `31` | Bounce `35` | `4.4` | Back-down (`down`) | `idle` *(from getup)* | `slam_heavy` / `call_ddt` | `*_front_grapple_v2.png` (18p) |
| 4 | **IRISH WHIP** | ALL (`0–100%`) | `Y` | 26 | 0.43s | Release `18` | Rope rebound | `0.0` | Standing `rope_run` | `idle` | `whip` / `whiff` | `*_front_grapple_v2.png` *(shared 4 tiers)* |
| 5 | **VERTICAL SUPLEX** | MEDIUM (`33–<66%`) | `A` | 66 | 1.10s | Tick `34` | Bounce `38` | `4.0` | Back-down (`down`) | `idle` *(from getup)* | `slam_heavy` / `call_suplex` | `*_medium_grapple_v2.png` (42p) |
| 6 | **PILEDRIVER** | MEDIUM (`33–<66%`) | `B` | 72 | 1.20s | Tick `36` (spike) | Tip-over `49` (0 dmg) | `5.4` | Back-down (`down`) | `idle` *(from getup)* | `slam_heavy` / `call_piledriver` | `*_medium_grapple_v2.png` (42p) |
| 7 | **HEADBUTT** | MEDIUM (`33–<66%`) | `X` | 30 | 0.50s | Tick `11` | Standing stagger | `3.2` | Standing `hit` *(no KD)* | `idle` | `punch_3` | `*_medium_grapple_v2.png` (42p) |
| 8 | **POWERBOMB** | HIGH (`66–<85%`) | `A` | 78 | 1.30s | Tick `48` | Bounce `51` | `6.6` | Back-down (`down`) | `idle` *(standing)* | `slam_heavy` / `call_power_slam` | `*_high_grapple_v2.png` (42p) |
| 9 | **SPINEBUSTER** | HIGH (`66–<85%`) | `B` | 66 | 1.10s | Tick `39` | Bounce `42` | `6.0` | Back-down (`down`) | `idle` *(standing)* | `slam_heavy` / `call_power_slam` | `*_high_grapple_v2.png` (42p) |
| 10 | **SWINGING NECKBREAKER** | HIGH (`66–<85%`) | `X` | 60 | 1.00s | Tick `32` | Bounce `35` | `5.6` | Back-down (`down`) | `idle` *(from getup)* | `slam_heavy` / `mat` | `*_high_grapple_v2.png` (42p) |
| 11 | **RAZOR'S EDGE** | CRITICAL (`85–100%`) | `A` | 96 | 1.60s | Tick `67` | Crucifix apex `27–37` | `8.4` | Back-down (`down`) | `idle` *(standing)* | `slam_finisher` / `call_power_slam` + `crowd_pop_big` | `*_critical_grapple_v2.png` (48p) |
| 12 | **SPEAR** | CRITICAL (`85–100%`) | `B` | 60 | 1.00s | Tick `32` | Torso hit `12` (0 dmg) | `7.6` | Back-down (`down`) | `idle` *(from kneel/rise)* | `slam_finisher` + `crowd_pop_big` | `*_critical_grapple_v2.png` (48p) |
| 13 | **F5** | CRITICAL (`85–100%`) | `X` | 90 | 1.50s | Tick `62` | Fireman's carry `21–31` | `8.0` | **Face-down (`down_prone`)** | `idle` *(standing)* | `slam_finisher` / `call_power_slam` + `crowd_pop_big` | `*_critical_grapple_v2.png` (48p) |

## 3. Roster Coverage & Additive Cache Summary

All **24 playable wrestlers** (`src/roster.py`) have full additive sprite sheets and isolated sidecar disk caches (with `CACHE_VERSION == 26` untouched):

- **Low Tier:** `assets/<id>_front_grapple_v2.png` (`24 × 18 = 432` frames) -> `assets/cache_32bit/fg_v2/`
- **Medium Tier:** `assets/<id>_medium_grapple_v2.png` (`24 × 42 = 1,008` frames) -> `assets/cache_32bit/mg_v2/`
- **High Tier:** `assets/<id>_high_grapple_v2.png` (`24 × 42 = 1,008` frames) -> `assets/cache_32bit/hg_v2/`
- **Critical Tier:** `assets/<id>_critical_grapple_v2.png` (`24 × 48 = 1,152` frames) -> `assets/cache_32bit/cg_v2/`
- **Total Additive Synchronized Grapple Frames:** **3,600 frames** across all 24 legends (zero original artwork modified).
