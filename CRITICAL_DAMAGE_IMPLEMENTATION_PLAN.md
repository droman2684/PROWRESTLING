# Critical-Damage Grapple Finishers — Master Implementation Plan (Phases 2–10)

## 1. Scope & Locked Four-Tier Mapping

| Button | Low (`0% – <33%`) | Medium (`33% – <66%`) | High (`66% – <85%`) | Critical (`85% – 100%`) |
|---|---|---|---|---|
| **A** | Body Slam (`54t/34`) | Vertical Suplex (`66t/34`) | Powerbomb (`78t/48`) | **Razor's Edge** (`96t/67`, supine) |
| **B** | Backbreaker (`65t/34+49`) | Piledriver (`72t/36+49`) | Spinebuster (`66t/39`) | **Spear** (`60t/32`, supine) |
| **X** | DDT (`67t/31`) | Headbutt (`30t/11`, stand) | Swinging Neckbreaker (`60t/32`) | **F5** (`90t/62`, **prone**) |
| **Y** | Irish Whip (`26t/18`) | Irish Whip *(shared)* | Irish Whip *(shared)* | Irish Whip *(shared)* |

- Thresholds configurable via `DamageTierConfig(medium_threshold=33.0, high_threshold=66.0, critical_threshold=85.0, high_tier_active=True, critical_tier_active=True)`.
- Universal across all 24 playable wrestlers (both attacker & defender roles); zero new meter, zero special chord, zero automatic pin or auto-KO.

## 2. Additive Sprite Synthesis Architecture (`src/critical_grapple_v2_synth.py`)

- Generate 24 strictly additive chroma-green sprite sheets: `assets/<id>_critical_grapple_v2.png` (`6 rows × 8 cols = 48 cells`, `1792 × 1260`, `224 × 210` px/cell).
- Synthesize exclusively from each wrestler's own untouched `assets/<id>_firepro.png` and `assets/<id>_aerial_ground16.png` (`roll_belly`, `elbow_dive`, `dive_apex`, `dive_drop`) with `preserve_bright_green=True` enforced for Mr. Perfect (`perfect`) and John Cena (`cena`).
- Dedicated multi-part anatomical pose composers:
  1. `_compose_crucifix_upright(...)` — **Razor's Edge Iconic T-Cross Silhouette:** Upright torso & straight/slightly-split extended legs with BOTH arms pivoted cleanly outward horizontally (`±72°`) from the wrestler's own raised-arm `lift_raw` silhouette — unmistakably distinct from the seated curled High-Tier Powerbomb!
  2. `_compose_spear_drive(...)` — **Explosive Short-Range Tackle:** Compact crouch, coiled burst, and horizontal shoulder-first diving drive derived from each wrestler's own `g_base` + `elbow_dive`/`dive_apex`, paired with defender's backward torso fold (`_compose_spear_fold_back`) and airborne horizontal recoil.
  3. `_compose_firemans_carry_prone(...)` & `_compose_prone_body(...)` — **Horizontal Across-Shoulders Fireman's Carry & Genuine Face-Down Prone Frames:** Built from each wrestler's own native face-down `roll_belly` / `elbow_dive` / `dive_drop` cells (ZERO flipped back-down sprites!), showing head/arms extending clearly on one side and legs/boots on the opposite side, rotating smoothly into face-down descent, prone mat impact, and settled prone knockdown (`cg_vic_f5_prone`).
- Calibration cell: Row 0 Col 4 (`cg_re_crucifix_hold`) locked strictly to exact `idle_h` for uniform height scaling across all 48 cells.
- Sidecar cache: `assets/cache_32bit/cg_v2/` (`CG_V2_CACHE_VERSION = 1`), preserving `CACHE_VERSION == 26` untouched.

## 3. Gameplay & Engine Integration Plan

1. **`src/sprite_32bit.py`:** Add `CRITICAL_GRAPPLE_V2_SHEET_KEYS` (`6×8`), `CG_V2_CACHE_VERSION = 1`, critical native anchor keys (`crucifix_grip`, `shoulder_carry`, `belly_mid`, `spear_shoulder`, `midsection`), and `_attach_critical_grapple_v2_poses()` invoked inside `load_single_wrestler_32bit()`.
2. **`src/grapple_moves_v2.py`:**
   - Extend `DamageTierConfig`, `DAMAGE_TIERS`, `classify_damage_tier()`, `classify_damage_tier_label()`, `CRITICAL_FRONT_GRAPPLE_LOADOUT`, `CRITICAL_MOVE_DAMAGE_DEFAULTS` (`RAZOR'S EDGE: 8.4`, `F5: 8.0`, `SPEAR: 7.6`), and `resolve_front_grapple_move()`.
   - Add authoritative 60 Hz paired specs: `RAZORS_EDGE_SPEC` (`96t`, impact `67`), `SPEAR_SPEC` (`60t`, visual contact `12`, impact `32`), and `F5_SPEC` (`90t`, impact `62`, `defender_end_state="down_prone"`).
3. **`src/moves.py` & `src/move_engine.py` & `src/sfx.py`:**
   - Register `"RAZOR'S EDGE"`, `"SPEAR"`, and `"F5"` in `MOVE_DEFS` (`tier="critical"`), `ROYAL_RUMBLE_STANDARD_MOVES`, `FRONT_GRAPPLE_CRITICAL_MOVES`, `MOVE_RR_CADENCE`, and WrestleFest move callouts (`call_power_slam` / `slam_finisher`).
4. **`src/main.py` & `src/match_manager.py`:**
   - Add minimal, non-disruptive `Wrestler.down_prone: bool = False` flag: renders `cg_vic_f5_prone` during `state == "down"` (and `cg_vic_f5_impact` during prone bounce), clears automatically on pin attempt (`try_pin`), downed roll dodge, or `getup`!
   - Wire critical-finisher impact feedback in `MatchManager` (`slam_finisher`, `crowd_pop_big`, mat bounce `142.0`, `finisher_stun_timer = 4.5` [meaningful finisher recovery weight without guaranteeing pinfall], shake `(0.26, 13.0)`, and `CRITICAL!` MASH HUD prompt).

## 4. Visual QA, Refinement & Automated Verification Plan

- **Sprite-Sheet QA:** Inspect generated `bret_critical_grapple_v2.png`, `perfect_critical_grapple_v2.png`, and `yokozuna_critical_grapple_v2.png` via `read_file` before running full capture.
- **In-Engine Capture (`tools/verify_critical_grapple_visuals.py`):** Capture all 3 finishers across **6 size/facing pairings** (`similar_R`, `similar_L`, `small_vs_small`, `small_vs_heavy`, `heavy_vs_small`, `heavy_vs_heavy`) + **near-rope & corner tests** + **all 24 wrestlers in both attacker & defender roles** + `critical_frame_inventory_measurements.json` + **60 Hz PNG sequences** encoded via Pillow into real-time (30 fps) and 0.25× slow-motion (15 fps) GIFs!
- **Direct Frame-by-Frame Inspection & Iteration:** Inspect every contact sheet via `read_file`; fix any floating, clipping, orientation, contact-gap, or timing defects at the root and re-inspect until spotless.
- **Automated Gate (`tests/test_critical_damage_finisher_gate.py`) + Full 20/20 Suite (`tests/run_all_gates.py`) + Live Perf Benchmark (`tools/benchmark_grapple_perf.py`) + Cryptographic SHA-256 Audit (`330/330` pre-Critical, `306/306` pre-High, `282/282` pre-Medium, `192/192` original unchanged).**
