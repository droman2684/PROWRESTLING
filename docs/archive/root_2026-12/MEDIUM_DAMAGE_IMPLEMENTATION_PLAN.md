# Medium Damage Grapple Implementation Plan (`MEDIUM_DAMAGE_IMPLEMENTATION_PLAN.md`)

**Target Spec:** `medium_damage_grapple_spec.md` (Tier-2 additive extension to `grapple_animation_spec.md`)

---

## Stage 1 — Pre-Implementation Baseline & Integrity Lock (Complete)
- Captured SHA-256 baseline checksums of all **282** existing PNG assets in `assets/` (`research/medium_grapple_v2/pre_implementation_graphics_sha256.json`) in addition to the existing 192-file Step-1 lock (`research/grapple_system_v2/original_artwork_sha256.json`).
- Confirmed all 17/17 existing automated gate suites pass at baseline.

## Stage 2 — Additive 42-Pose Native Artwork Production (All 24 Wrestlers)
- Create `src/medium_grapple_v2_synth.py` synthesizing `assets/<wid>_medium_grapple_v2.png` (`6×7 = 42` cells, `224×210` per cell → `1568×1260`, matte `CHROMA_GREEN = (45, 122, 71)`).
- Source strictly from each wrestler's untouched `assets/*_firepro.png` (respecting `preserve_bright_green` for Mr. Perfect & John Cena, exact character palette, outline weight, attire, hair/facial hair, and height scale).
- Author anatomically accurate multi-part & pose-specific sprites for every missing transition:
  - **Vertical Suplex (15 poses):** `mg_sup_crouch`, `mg_sup_lift_mid`, `mg_sup_apex`, `mg_sup_fall_1`, `mg_sup_fall_2`, `mg_sup_fall_3`, `mg_sup_impact`, `mg_sup_roll`, `mg_vic_sup_toeoff`, `mg_vic_sup_diag_up`, `mg_vic_sup_near_inv`, `mg_vic_sup_inverted`, `mg_vic_sup_desc_1`, `mg_vic_sup_desc_2`, `mg_vic_sup_desc_3`.
  - **Piledriver (18 poses):** `mg_pd_wide_crouch`, `mg_pd_lift_mid`, `mg_pd_apex_hold`, `mg_pd_drop_1`, `mg_pd_drop_2`, `mg_pd_drop_3`, `mg_pd_sit_impact`, `mg_pd_sit_release`, `mg_pd_turn_hand`, `mg_vic_pd_folded`, `mg_vic_pd_toeoff`, `mg_vic_pd_diag_inv`, `mg_vic_pd_inverted`, `mg_vic_pd_drop`, `mg_vic_pd_impact`, `mg_vic_pd_tip_away`, `mg_vic_pd_roll_out`, `mg_vic_pd_back_roll`.
  - **Headbutt (9 poses):** `mg_hb_grip`, `mg_hb_cock`, `mg_hb_lunge`, `mg_hb_contact`, `mg_hb_recoil`, `mg_vic_hb_held`, `mg_vic_hb_impact`, `mg_vic_hb_stagger_1`, `mg_vic_hb_stagger_2`.
- Extend `src/sprite_32bit.py` with additive sidecar loader `_attach_medium_grapple_v2_poses()` (`assets/cache_32bit/mg_v2/`) and native-pixel contact anchor measurements (`facelock_arm`, `waist`, `hips`, `forehead`, `shoulder_grip`, `thigh_pocket`, `crown`, `upper_back`) without modifying `CACHE_VERSION = 26`.

## Stage 3 — Configurable Damage-Tier Routing & Immutable Move Snapshots
- Extend `src/grapple_moves_v2.py`:
  - Add configurable `DamageTierConfig(medium_threshold=33.0, high_threshold=66.0)` and `DEFAULT_TIER_GRAPPLE_LOADOUTS`:
    - `LIGHT` / `LOW` (`< 33%`): `A: BODY SLAM`, `B: BACKBREAKER`, `X: DDT`, `Y: IRISH WHIP`
    - `MEDIUM` (`33% .. < 66%`): `A: VERTICAL SUPLEX`, `B: PILEDRIVER`, `X: HEADBUTT`, `Y: IRISH WHIP`
    - `HEAVY` / `HIGH` (`>= 66%`, reserved): inherits Medium tier until High tier is explicitly defined.
  - Add frozen `MoveSelectionSnapshot` dataclass captured at input acceptance so mid-move damage fluctuations never swap the active move.
  - Author exact 60 Hz `PairedMoveSpec` tables (zero runtime sprite rotation — `atk_angle=0, vic_angle=0`):
    - `VERTICAL_SUPLEX_SPEC`: 66 ticks, primary impact tick 34 (`dmg=4.0`), grounded attacker roll/kneel/rise recovery `36..65` → `idle`, defender → `down`.
    - `PILEDRIVER_SPEC`: 72 ticks, primary impact tick 36 (`dmg=5.4`), soft rollover mat thud tick 49 (`0` extra dmg), seated release/turn/kneel/rise `38..71` → `idle`, defender tip/roll → `down`.
    - `HEADBUTT_SPEC`: 30 ticks, primary impact tick 11 (`dmg=3.2`), attacker remains standing → `idle`, defender staggers backward → `hit` (`HIT_STUN_HEAVY`) unless existing dizzy/KO threshold (`dizzy_meter >= 90` or `damage >= 100`) triggers knockout/dizzy.
    - `IRISH_WHIP_SPEC`: **unchanged single shared instance** referenced identically across all damage tiers.

## Stage 4 — Gameplay, Audio & HUD Integration
- Update `src/moves.py`: register `"VERTICAL SUPLEX"` (`tick_spec=True`, `dur=66/60`, `dmg=4.0`), update `"PILEDRIVER"` (`tick_spec=True`, `dur=72/60`, `dmg=5.4`), and `"HEADBUTT"` (`tick_spec=True`, `dur=30/60`, `dmg=3.2`, `victim_knockdown=False`, `victim_end_state="hit"`). Keep legacy `"SUPLEX"` untouched for existing Royal Rumble gate compatibility.
- Update `src/match_manager.py`:
  - Snapshot immutable `MoveSelectionSnapshot` on `start_throw()` across all human & CPU acceptance sites (TIMING, MASH live-threshold, choose, choose-timeout).
  - Support non-knockdown stagger handoff (`HEADBUTT`) with existing dizzy/KO threshold escalation, zero mat-bounce on standing Headbutt, crisp `punch_3` contact audio on Headbutt, `slam_heavy` on Vertical Suplex & Piledriver, and soft rollover mat cue on Piledriver tick 49.
  - Update MASH `"MOVE READY!"` prompt to display the active opponent damage tier's moves.
- Update `src/sfx.py`: add `"VERTICAL SUPLEX": "call_suplex"` to `MOVE_NAME_TO_CALL_CUE`.

## Stage 5 — Frame-by-Frame Visual Verification & Slow-Motion Recordings
- Build `tools/verify_medium_grapple_visuals.py` to execute every new move in the real `MatchSimulation` + 640×360/1280×720 renderer across:
  - Both Left and Right facings.
  - Four size pairings: Small vs Large (`hbk` vs `yokozuna`), Large vs Small (`yokozuna` vs `hbk`), Similar Height (`bret` vs `hbk`), and Heavyweight vs Heavyweight (`hogan` vs `nash`).
  - All 24 roster wrestlers as attacker & defender coverage sweep.
- Capture sequential contact sheets, native-scale enlarged views, normal-speed GIF/MP4 clips, and slow-motion (0.25×) review strips; visually inspect every frame with `read_file` and refine any contact/alignment/silhouette defects before final sign-off.

## Stage 6 — Regression Suite, Integrity Proof & Reports
- Create `tests/test_medium_damage_grapple_gate.py` (registered in `tests/run_all_gates.py` → 18/18 suites) verifying:
  - Threshold boundary matrix (`0%`, `32.99%`, `33.0%`, `33.01%`, `65.99%`, `66.0%`, `100.0%`) + custom threshold configurability.
  - Mid-move damage mutation immutability, single-impact damage firing, held-button non-spam, CPU parity, hit-stop sync, mid-air 3rd-party interruption, ring-edge bounds, and bit-identical Irish Whip across Low vs Medium tiers.
  - Full 282/282 pre-implementation PNG SHA-256 verification + 192/192 original art lock + `CACHE_VERSION == 26`.
- Deliver all required reports: `ANIMATION_FRAME_INVENTORY.md`, `ANIMATION_VALIDATION_REPORT.md`, `GRAPPLE_REGRESSION_TEST_REPORT.md`, and `GRAPHICS_INTEGRITY_REPORT.md`.
