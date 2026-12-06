# Empire Sports Pro Wrestling — Complete Main 3D Game Audit & Implementation Plan

**Scope:** Main 3D Game only (`src/exhibition3d.py`, `src/play3d.py`, `src/main.py`, `src/prototype.py`, `src/match_manager.py`, `src/match_modes3d.py`, `src/match_action.py`, `src/ratings.py`, `src/movesets.py`, `src/ai_brain.py`, `src/sim_ai.py`, `src/difficulty3d.py`, `src/feel_profile.py`, `src/federation3d.py`, `src/title_ladder3d.py`, `src/sfx.py`, `src/render3d/*`, `assets/`, `build/live/`, `EmpireProWrestling.spec`).
*(Browser PC Front Office `web_app.py` / `web_ui/` explicitly excluded.)*

---

## 1. Executive Scorecard

| Subsystem | Grade | Status Summary |
| :--- | :---: | :--- |
| **Roster, 3D Rigs & Assets** | **A** | 28 playable 3D legends + 3D Referee verified clean across `build/live/`, `poses.json`, `roster.py`, `entrance3d.py`, `ratings.py`, `movesets.py`, `federation3d.py`, and `assets/ui3d/tile_*.png`. Minor gap: `anvil` & `irs` missing custom strike kits in `render3d/strikes.py`. |
| **Core 3D Movement, Combat & Rendering** | **A-** | 7/7 core biomechanical & entrance gates PASS (`p0_movement_realism`, `human_movement_audit`, `striking_mechanics`, `grappling_mechanics`, `combat_handoff_phase3`, `non_grapple_env`, `entrances3d`), plus `running_kick_dropkick_gate` PASS. Remaining polish: sprint/rope-brace foot-lock drift, braking pivot step, dropkick back-bump recovery, and `straight` punch duration drift (`0.612s` vs `0.28s`). |
| **Gameplay Mechanics, AI & Ratings** | **B+** | 0–99 ratings, 5-archetype `Direction + A/B/X` movesets, competitive action pacing, Fighting Spirit, rope-crawl, and 4 difficulty tiers all active. **3 real bugs found:** duplicate overlapping pin kick-out HUD bars in `hud3d.py`, difficulty scaling leaking into CPU-vs-CPU matches in `difficulty3d.py`, and missing `ref_count` / `cage_hit` SFX cues. |
| **Specialty Match Modes** | **B+** | 8 modes (Regular, Steel Cage, Hell in a Cell, Tag Team, Last Man Standing, Tables, Falls Count Anywhere, 20-Man Royal Rumble). `match_modes3d_gate` PASS, but `tag_team3d_gate` & `federation_rumble3d_gate` FAIL because 3D Referee was added to `sim_bridge.live_items_for()` without updating Rumble/test expectations. |
| **Menus, Navigation & UI Ergonomics** | **B-** | Mouse-first toolbars & 12-month × 4-week Federation Calendar upgraded `main`, `select`, `type`, `ring`, `ladder_select`, and `fed_hub`. **Gaps:** `tag_partners`, `ladder_hub`, and `ladder_champ` are still keyboard/gamepad-only; `exhibition3d.py` is a 4,558-line monolith. |
| **Packaging, Persistence & Release Hygiene** | **C+** | **Critical `.exe` bug:** `difficulty3d.py` and `feel_profile.py` write `game_settings.json` relative to `__file__` (ephemeral `_MEIPASS` in frozen builds) instead of `app_paths.get_user_data_dir()`, so settings reset on every launch of `EmpireProWrestling.exe`. Also `EmpireProWrestling.spec` is missing `difficulty3d`, `feel_profile`, `audio_dsp`, `move_engine`, `display_presenter`, and `wrestler_profiles` from `hiddenimports`. |

---

## 2. Verified Bugs & Regressions (P0 — Fix Immediately)

Every item below was reproduced directly via automated tests or static/runtime inspection:

### P0-1: Frozen `.exe` Settings Persistence Failure (`difficulty3d.py` & `feel_profile.py`)
- **Evidence:** Both `src/difficulty3d.py:26` and `src/feel_profile.py:26` hardcode:
  `_SETTINGS = Path(__file__).resolve().parents[1] / "game_settings.json"`
- **Impact:** In `EmpireProWrestling.exe` (PyInstaller bundle) or read-only `Program Files` installs, `__file__` resolves to a non-writable or temporary directory. Players' Difficulty (`EASY/NORMAL/HARD/LEGEND`) and Feel (`CLASSIC/METHODICAL`) selections silently fail to persist across launches.
- **Fix:** Route `_SETTINGS` through `app_paths.get_user_data_path("game_settings.json")` (matching `federation3d.py` and `title_ladder3d.py`).

### P0-2: Missing `hiddenimports` in `EmpireProWrestling.spec`
- **Evidence:** Dynamic / function-local imports in `src/exhibition3d.py` and `src/play3d.py` import modules that are **not listed** in `EmpireProWrestling.spec` lines 27–80:
  - `difficulty3d`
  - `feel_profile`
  - `audio_dsp`
  - `move_engine`
  - `display_presenter`
  - `wrestler_profiles`
- **Impact:** PyInstaller static analysis can omit function-local imports in clean rebuilds, causing silent fallback or `ModuleNotFoundError` when toggling F4 Game Feel or AI Difficulty in the `.exe`.
- **Also clean up:** Exclude dev test harnesses (`rig_harness_test.npz`, `vader_test_harness.npz`) from `build/live` bundle and update the stale `"20 live 3D rigs"` comment to 28.

### P0-3: Duplicate Overlapping Pin Kick-Out Bars in `render3d/hud3d.py`
- **Evidence:** In `src/render3d/hud3d.py`:
  - Line 326 calls `_draw_action_hud(...)` which draws `ad.pin_meter` (`TAP [A] IN GOLD ZONE TO KICK OUT!`) at `H - 124*u`.
  - Line 353 *also* calls `_escape_needle(...)` when `_SG.NEEDLE_ESCAPE` is True (default in `CLASSIC` feel), drawing a second bar (`KICK OUT! PRESS IN THE GREEN`) at `H - 150*u` directly above/overlapping it with conflicting button instructions.
- **Fix:** Unify on a single kick-out meter: when `_SG.NEEDLE_ESCAPE` is active, suppress `ad.pin_meter` drawing in `_draw_action_hud` (or vice versa) so only one coherent pin bar renders.

### P0-4: 2 Silent / Missing SFX Cues in `src/sfx.py`
- **Evidence:**
  - `sfx.play("ref_count", ...)` is called in `src/match_modes3d.py:78` (Last Man Standing 10-count) and `src/match_action.py:306` (pin counts), but `"ref_count"` does **not** exist in `src/sfx.py`.
  - `sfx.play("cage_hit", ...)` is called in `src/match_modes3d.py:546` (Steel Cage & Hell in a Cell wall slams), but `"cage_hit"` does **not** exist in `src/sfx.py`.
- **Fix:** Synthesize/register crisp `"ref_count"` (mat slap + referee voice/thump) and `"cage_hit"` (metallic chain-link rattle + heavy clang) cues in `src/sfx.py`.

### P0-5: 3 Failing Automated Test Gates (Exact Root Causes)
1. **`tests/test_classic_feel_gate.py` (3 failures):**
   - `CPU vs CPU: no damage or pace scaling at any level` — **Real bug in `src/difficulty3d.py:89`:** Because `TUNING["NORMAL"]` was rebalanced away from identity (`act_gap=0.95, human_damage=0.96`), CPU-vs-CPU matches fall back to `TUNING[DEFAULT]` and get non-1.0 multipliers applied. Fix: define a neutral `_NEUTRAL = {"act_gap": 1.0, "cpu_damage": 1.0, "human_damage": 1.0, "mash": 1.0, "move_shift": 0.0, "human_zone": 1.0, "cpu_zone": 1.0, "cpu_rev_prob": 0.14}` for CPU-vs-CPU matches!
   - `NORMAL changes nothing` — Intentional rebalance made NORMAL slightly more competitive; either keep NORMAL identity and shift our tougher tuning to HARD/LEGEND, or update the test contract if Dan wants NORMAL to stay tougher.
   - `straight 0.612 s (2D 0.28)` — `straight_punch` duration in `render3d/strike_library.py` (`0.85s * 0.72 = 0.612s`) drifted far slower than the 2D target (`0.28s`). Shorten `straight_punch` base duration to ~`0.42s` (so CLASSIC `0.72x` hits `~0.30s`).
2. **`tests/test_tag_team3d_gate.py` (1 failure):**
   - `AssertionError: Expected 4 live 3D wrestler items, got 5` (line 140) — Caused by `sim_bridge.live_items_for()` now appending the live 3D `referee` rig. Fix: tag referee items with `is_referee=True` / update test to count non-referee fighters (`4`) + verify referee (`1`).
3. **`tests/test_federation_rumble3d_gate.py` (1 failure):**
   - `AssertionError: assert len(live_items) == len(rm.active_fighters(sim.wrestlers))` (line 71) — Same cause: live 3D referee is included inside `live_items` during a 20-Man Royal Rumble! In a Rumble (no pinfalls), either omit the in-ring referee or filter `is_referee` cleanly.

### P0-6: Minor Code Defects Found During Static Audit
- **`src/render3d/strikes.py`:** New legends `anvil` (Jim Neidhart) and `irs` (I.R.S.) are missing from `_HEAVY_PUNCH_KIT` and `_KICK_KIT` (falling back to generic strikes instead of powerhouse/dirty-heel kits).
- **`src/render3d/renderer.py:82 & 94`:** Duplicate dataclass field `tape` on `Look` (`tape: tuple = (0.92, 0.92, 0.90)` at line 82 is shadowed by `tape: bool = True` at line 94).

---

## 3. Deep Audit by Subsystem

### A. Automated Test Suite Health (17 Core 3D Gates Run)
- **Feature & Mode Gates (7 / 10 PASS):**
  - PASS: `test_title_ladder3d_gate.py`, `test_match_modes3d_gate.py`, `test_competitive_action_gate.py`, `test_ratings_impact_gate.py`, `test_archetype_movesets_gate.py`, `test_running_kick_dropkick_gate.py`, `test_desktop_ui_calendar_gate.py`
  - FAIL: `test_federation_rumble3d_gate.py`, `test_tag_team3d_gate.py`, `test_classic_feel_gate.py`
- **Core 3D Biomechanical / Rendering / Entrance Gates (7 / 7 PASS):**
  - PASS: `test_p0_movement_realism_gate.py`, `test_human_movement_audit_gate.py`, `test_striking_mechanics_gate.py`, `test_grappling_mechanics_gate.py`, `test_combat_handoff_phase3_gate.py`, `test_non_grapple_env_gate.py`, `test_entrances3d_gate.py`.

### B. Navigation & Menu Ergonomics (`src/exhibition3d.py`)
- **What Works Well:**
  - Mouse-first top navigation bar (`< MENU`, `1. WRESTLERS`, `2. MATCH TYPE`, `3. RING`, `START MATCH >`, `AI: NORMAL v`) across Exhibition flow.
  - Federation Hub (`1. SHOW CARD`, `2. RIVALRIES`, `3. ROSTER`, `4. TITLES`, `5. CALENDAR`, `6. SETTINGS`) has full mouse click, hover, tooltip, quick-play/quick-sim buttons, and 12-month × 4-week calendar view.
- **What Still Needs Work:**
  1. **Keyboard/Gamepad-Only Dead Zones:** `tag_partners` (`draw_tag_partners`), `ladder_hub` (`draw_ladder_hub`), `ladder_champ` (`draw_ladder_champion`), in-match **Pause Menu**, and **Post-Match Results** screen still lack mouse click hitzones.
  2. **Monolith Size:** `src/exhibition3d.py` is **4,558 LOC** (and `src/main.py` is **6,216 LOC**). Splitting `exhibition3d.py` into `ui3d_exhibition.py`, `ui3d_ladder.py`, and `ui3d_federation.py` will cut regression risk dramatically.
  3. **In-Match Controls Discoverability:** The Pause Menu now has an archetype Move List overlay, and bottom contextual strips exist for lock-up, running, top-rope, downed, and cage — but **weapon pickups** (chairs/tables/ringside props) and **Irish-whip rebound dropkick (`B`)** have no on-screen prompt when eligible.

### C. Gameplay, Combat & AI (`main.py`, `prototype.py`, `movesets.py`, `match_action.py`, `ai_brain.py`)
- **Strengths:**
  - 5-archetype `Direction + A/B/X` movesets (`POWERHOUSE`, `TECHNICIAN`, `HIGH_FLYER`, `BRAWLER`, `GIANT`) with OVR/7-attribute ratings driving damage, reversal odds, stamina, speed, and kick-out resilience.
  - Irish-whip rebound two-boot dropkick, timed lock-up leverage surge, Fighting Spirit comeback aura, submission rope-crawl, and Steel Cage pull-down counterplay all work cleanly.
- **Gaps & Opportunities:**
  1. **Unify Pin Kick-Out System:** Currently both `sim_grapple.NEEDLE_ESCAPE` and `match_action.pin_meter` run simultaneously. Consolidate into one single, responsive kick-out system with clear visual feedback and consistent `ref_count` audio.
  2. **Archetype Depth Beyond Standing/Grapple:** Top-rope dives (`top_rope`), corner attacks, and ground attacks (`downed`) are still largely shared across archetypes. Differentiating High-Flyer top-rope moves (Diving Elbow / Moonsault / Frog Splash) vs Giant/Powerhouse (Big Splash / Vader Bomb) will make roster picks feel even more distinct.
  3. **CPU Tag Team & Rumble Awareness:** Tag partner apron saves work, and Rumble 20-man queue works, but CPU partners rarely set up double-team corner spots, and Rumble CPU wrestlers can cluster in the ring center instead of actively driving high-damage foes toward the ropes for over-the-top eliminations.

### D. 3D Animation, Physics & Visual Presentation (`src/render3d/*`)
- **Strengths:**
  - Dual-quaternion GPU skinning, 2048 PCF shadows, 4x MSAA, dynamic spring-physics ring ropes, 28 distinct live 3D legend meshes + rigged 3D referee, entrance walks with pyro/titantron/crowd heat.
  - Recent running realism & non-wrapping forward kick fixes eliminated foot-floating, robotic arms, and side-wrapping kicks.
- **Remaining Visual / Biomechanical Polish:**
  1. **Sprint & Rope-Brace Foot-Lock Drift:** Full-speed `rope_run` and `rope_brace` still show ~`8.0 in` p95 foot-lock drift; adding a dedicated braking catching-step and tighter stride-to-speed clamp on rope approach will lock feet to the canvas.
  2. **Dropkick Landing & Recovery:** The new airborne two-boot Irish-whip dropkick looks crisp in flight, but transitions directly back to upright stance instead of a TV-authentic back-bump + kip-up/roll recovery.
  3. **3D Referee Pin-Count Synchronization:** `sim_bridge.py` calls `poses.ref_count(...)`, and adding the missing `"ref_count"` SFX + syncing the referee's mat-slap frame with the `1 / 2 / 3` HUD pop will sell near-falls dramatically.
  4. **Hell in a Cell Roof / Cage Camera Occlusion:** When wrestlers fight near the front-facing HIAC/Steel Cage wall, camera zoom occasionally clips close to the chain-link mesh; slight front-wall alpha fade near the camera frustum improves visibility.

### E. Roster, Federation & Title Ladder (`federation3d.py`, `title_ladder3d.py`, `ratings.py`)
- **Strengths:**
  - 28 legends with realistic 0–99 OVR ratings, 7 default tag teams (including Hart Foundation & Money Inc.), 3-slot Federation saves, 12-month PPV calendar, Rivalries, Title Lineage, and Claude Booker integration.
- **Gaps:**
  1. **No In-Game Wrestler Rating / Attire Viewer Card:** Players can see OVR on select tiles and Federation Roster, but cannot click a wrestler to view a clean full 7-attribute radar/bar breakdown (`POW/TEC/SPD/BWL/STA/TGH/CHA`) + Finisher + Archetype Move List before starting a match.
  2. **Title Ladder Mouse Support & Progression Polish:** `ladder_hub` and `ladder_champ` need mouse buttons matching the rest of the PC UI.

---

## 4. Prioritized Implementation Roadmap

### Phase 1: P0 Bug Fixes & Clean Green Test Suite (High Impact, Low Risk — ~1–2 hrs)
1. **Fix `difficulty3d.py` & `feel_profile.py`:**
   - Route `_SETTINGS` through `app_paths.get_user_data_path("game_settings.json")` so `.exe` saves persist.
   - Add `_NEUTRAL` table in `difficulty3d.py` so CPU-vs-CPU matches are never skewed by human difficulty.
2. **Fix `render3d/hud3d.py`:**
   - Eliminate the duplicate overlapping pin kick-out bar when `NEEDLE_ESCAPE` is active.
3. **Fix `src/sfx.py`:**
   - Add synthesized `"ref_count"` and `"cage_hit"` SFX cues.
4. **Fix `render3d/strikes.py` & `render3d/strike_library.py` & `render3d/renderer.py`:**
   - Add `anvil` and `irs` to `_HEAVY_PUNCH_KIT` and `_KICK_KIT`.
   - Tune `straight_punch` duration back into the CLASSIC target window (`~0.30s`).
   - Remove duplicate `tape` field in `renderer.Look`.
5. **Fix `EmpireProWrestling.spec`:**
   - Add `difficulty3d`, `feel_profile`, `audio_dsp`, `move_engine`, `display_presenter`, `wrestler_profiles` to `hiddenimports`; exclude `*_harness*.npz` from `build/live` bundle.
6. **Fix `test_tag_team3d_gate.py` & `test_federation_rumble3d_gate.py`:**
   - Tag 3D referee items cleanly (`is_referee=True`), omit in-ring referee during Royal Rumble (no pinfalls), and verify **17/17 core 3D gates PASS**.

### Phase 2: Complete PC Mouse & UI Polish (~2–3 hrs)
1. Add full mouse hitzones & hover states to `tag_partners`, `ladder_hub`, `ladder_champ`, **Pause Menu**, and **Post-Match Results** screen in `exhibition3d.py`.
2. Add a clickable **Wrestler Bio / Ratings & Move List Drawer** on Exhibition Select and Federation Roster.
3. Add contextual HUD prompts for **Weapon Pickup (`E`)** and **Irish-Whip Rebound Dropkick (`B`)**.

### Phase 3: 3D Animation & Match Presentation Polish (~3–4 hrs)
1. Add back-bump + kip-up/roll recovery to the airborne two-boot dropkick.
2. Add braking catching-step and tighten `rope_run` / `rope_brace` foot-lock clamp.
3. Sync 3D Referee `poses.ref_count` mat-slap impact with the new `"ref_count"` SFX and `1-2-3` broadcast pop.
4. Add front-wall chain-link alpha fade for Steel Cage / Hell in a Cell camera clarity.

### Phase 4: Gameplay Depth & Code Maintainability (~4–6 hrs)
1. Archetype-differentiated Top-Rope dives and Ground attacks in `movesets.py` / `main.py`.
2. Smarter Royal Rumble CPU rope-throw targeting so AI actively pursues eliminations on high-damage opponents.
3. Modularize `src/exhibition3d.py` (4,558 LOC) into focused UI modules (`ui3d_exhibition.py`, `ui3d_ladder.py`, `ui3d_federation.py`).

---

## 5. Verification Log
- Inventory script: `audit_inventory.py` — 28/28 playable 3D rigs verified across `build/live/`, `build/sprites/*_poses.json`, `roster.py`, `entrance3d.py`, `ratings.py`, `movesets.py`, `federation3d.py`, `assets/ui3d/tile_*.png`.
- Feature & Mode Gate Sweep: 7/10 PASS; 3 FAIL (`test_federation_rumble3d_gate.py`, `test_tag_team3d_gate.py`, `test_classic_feel_gate.py`) — all root-caused above.
- Core 3D Biomechanical & Entrance Gate Sweep: **7/7 PASS** (`test_p0_movement_realism_gate.py`, `test_human_movement_audit_gate.py`, `test_striking_mechanics_gate.py`, `test_grappling_mechanics_gate.py`, `test_combat_handoff_phase3_gate.py`, `test_non_grapple_env_gate.py`, `test_entrances3d_gate.py`). Overall: **14/17 gates PASS**, 3 FAIL.
