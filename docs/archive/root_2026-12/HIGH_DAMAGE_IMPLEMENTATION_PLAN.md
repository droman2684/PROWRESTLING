# High-Damage Grapple Implementation Plan (`HIGH_DAMAGE_IMPLEMENTATION_PLAN.md`)

**Target Spec:** `high_damage_grapple_spec.md` (Tier-3 additive extension completing all 3 damage tiers / 10 distinct front-grapple moves)

---

## Master Locked Mapping (All 3 Tiers)
| Button | Low (`0% – <33%`) | Medium (`33% – <66%`) | High (`66% – 100%`) |
|---|---|---|---|
| **A** | Body Slam (54t / 34) | Vertical Suplex (66t / 34) | **Powerbomb (78t / 48)** |
| **B** | Backbreaker (65t / 34+49) | Piledriver (72t / 36+49) | **Spinebuster (66t / 39)** |
| **X** | DDT (67t / 31) | Headbutt (30t / 11) | **Swinging Neckbreaker (60t / 32)** |
| **Y** | Irish Whip (26t / 18) | Irish Whip (shared) | **Irish Whip (shared)** |

## Execution Phases
1. **Graphics Lock (Complete):** SHA-256 baseline recorded for all **306** pre-Tier-3 PNG files (`research/high_damage_grapple_v2/pre_high_graphics_sha256.json`).
2. **Additive 42-Pose High-Damage Sprite Production (`src/high_grapple_v2_synth.py`):**
   - Synthesize `assets/<wid>_high_grapple_v2.png` (`6×7 = 42` cells, `1568×1260`) for all 24 wrestlers strictly from untouched `*_firepro.png` sheets:
     - **Powerbomb (18 poses):** 9 attacker (prep, deep crouch, lift rise, hoist high, tall standing apex, drive 1/2, release, standing knee-dip recoil) + 9 defender (curl, inverted lift, rotating up, dedicated upright high-seated apex with hanging bent shins, tilt back, descent 1/2, pre-impact, back impact compression).
     - **Spinebuster (13 poses):** 7 attacker (loaded squat, short-lift carry, pivot step, 3/4 chest turn, low drive, low flexed impact follow-through, withdraw) + 6 defender (upright airborne carried silhouette, quarter-turn, back-down diagonal turn, horizontal descent, pre-impact, spine smash compression).
     - **Swinging Neckbreaker (11 poses):** 6 attacker (upper-body hold, pivot foot turn, 3/4 swing turn, low-elevation diagonal fall, side/back landing, supported side-roll) + 5 defender (whole-body quarter turn, coordinated full-body turn, low diagonal fall, pre-impact, upper-back/shoulder landing impact).
   - Inspect generated sheets across diverse body types & bright-green gear before integration.
3. **Sidecar Loader & Anchors (`src/sprite_32bit.py`):**
   - Add `HIGH_GRAPPLE_V2_SHEET_KEYS`, `HG_V2_CACHE_VERSION`, and `_attach_high_grapple_v2_poses()` (`assets/cache_32bit/hg_v2/`), keeping `CACHE_VERSION = 26` untouched.
   - Measure dedicated high-tier native anchors (`shoulder_seat`, `seat_hips`, `chest_cradle`, `neck_hold`, `upper_back`, `mid_back`).
4. **Tier-3 Routing & Paired 60 Hz Timelines (`src/grapple_moves_v2.py`, `src/moves.py`, `src/move_engine.py`, `src/match_manager.py`):**
   - Activate `DamageTierConfig.high_tier_active = True` with `HIGH_FRONT_GRAPPLE_LOADOUT`.
   - Extend `TickPoseRow` with optional lateral depth offsets (`atk_l`, `vic_l`, default `0.0`) for Spinebuster & Neckbreaker rotational arcs.
   - Author `POWERBOMB_SPEC` (78t / impact 48), `SPINEBUSTER_SPEC` (66t / impact 39), and `SWINGING_NECKBREAKER_SPEC` (60t / impact 32); share exact `IRISH_WHIP_SPEC`.
   - Update MASH prompt HUD to display Low / Medium / High button labels dynamically based on defender's live damage!
   - Reuse existing WrestleFest SFX (`grab`, `lift`, `whiff`, `slam_heavy`, `bounce`, `mat`, `impact_grunt_heavy`, plus `call_power_slam` on Spinebuster / Powerbomb impact!).
5. **In-Engine Visual QA, Frame-by-Frame Contact Sheets, Clips & Refinement:**
   - Execute all 3 High-Damage moves inside real `MatchSimulation` + `render_frame_32` across 6 size/direction pairings (`small×small`, `small×heavy`, `heavy×small`, `heavy×heavy`, `similar R`, `similar L`, plus `all 24 wrestlers` coverage!).
   - Also capture normal-speed & 0.25× slow-motion animated GIFs (using `research/wrestlefest_audio/.venv` or Pillow/FFmpeg) for BOTH Medium and High tiers, inspect every contact sheet pixel-by-pixel via `read_file`, and fix any alignment/clipping/overlap defects!
6. **Full Regression, Performance & Deliverables:**
   - Add `tests/test_high_damage_grapple_gate.py` (registered in `tests/run_all_gates.py` → **19/19 suites**!), measure live frame pacing & first-execution latency (Spec §12), verify **306/306** pre-High + **282/282** pre-Medium + **192/192** original SHA-256 hashes, and deliver all final reports!
