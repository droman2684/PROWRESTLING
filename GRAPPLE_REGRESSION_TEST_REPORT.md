# Medium-Damage Grapple Acceptance & Regression Test Report

## 1. Executive Summary

The Tier-2 Medium-Damage Grapple System (**Vertical Suplex**, **Piledriver**, **Headbutt**, and shared **Irish Whip**) passed **100% of dedicated Medium-Damage acceptance gates (`5/5`)**, **100% of Low-Damage Front Grapple v2 gates (`5/5`)**, and **all `19/19` repository-wide verification suites** (`tests/run_all_gates.py`, exit code `0`).

## 2. Dedicated Medium-Damage Gate Results (`tests/test_medium_damage_grapple_gate.py`)

| Gate Check | What Was Verified | Result |
|---|---|---|
| `[MED-GRAPPLE 1/5]` | Locked Low/Medium/High threshold boundaries (`0%`, `32.99%`, `33.0%`, `65.99%`, `66.0%`, `100%`), configurable `DamageTierConfig`, and `high_tier_active=False` fallback | **PASS** |
| `[MED-GRAPPLE 2/5]` | Defender-only tiering (95% attacker vs 5% defender -> Low; 0% attacker vs 45% defender -> Medium), immutable `MoveSelectionSnapshot` mid-move damage mutation immunity, CPU resolver parity, and rapid-input non-spam | **PASS** |
| `[MED-GRAPPLE 3/5]` | Exact 60 Hz tick timelines: Vertical Suplex (`66t`, impact `34`), Piledriver (`72t`, spike `36` + tip-over `49`), Headbutt (`30t`, impact `11`, standing stagger `hit` without knockdown), shared Irish Whip (`26t`, release `18`, bit-identical across tiers) | **PASS** |
| `[MED-GRAPPLE 4/5]` | Hit-stop synchronization, mid-air grapple interruption recovery (no frozen wrestler or floating Z), ring-edge/corner clamping, and full Low-Damage move regression | **PASS** |
| `[MED-GRAPPLE 5/5]` | `282/282` pre-implementation PNG SHA-256 unchanged, `CACHE_VERSION == 26`, all `24 × 42` additive poses loaded cleanly, and size/facing pairing execution (`R`/`L`, small/heavy) | **PASS** |

## 3. Damage Threshold & Input Resolution Matrix

| Defender Damage | Resolved Tier | `A` | `B` | `X` | `Y` |
|---:|---|---|---|---|---|
| `0.00%` | `LOW` | Body Slam | Backbreaker | DDT | Irish Whip |
| `32.99%` | `LOW` | Body Slam | Backbreaker | DDT | Irish Whip |
| `33.00%` | `MEDIUM` | Vertical Suplex | Piledriver | Headbutt | Irish Whip |
| `49.50%` | `MEDIUM` | Vertical Suplex | Piledriver | Headbutt | Irish Whip |
| `65.99%` | `MEDIUM` | Vertical Suplex | Piledriver | Headbutt | Irish Whip |
| `66.00%` *(with `high_tier_active=False`)* | `MEDIUM` fallback | Vertical Suplex | Piledriver | Headbutt | Irish Whip |
| `66.00%` *(default `high_tier_active=True`)* | `HIGH` | Powerbomb | Spinebuster | Swinging Neckbreaker | Irish Whip |

## 4. Compatibility & Legacy Regression Findings

- **Single Legacy Assertion Updated (`tests/test_full_16frame_expansion_gate.py:194-195`):** Because `HEADBUTT` was upgraded from legacy `throws16` keyframes (`headbutt_cock`/`headbutt_smash`) to the dedicated 60 Hz Medium-Damage `HEADBUTT_SPEC` (`mg_hb_cock`/`mg_hb_contact`), `test_4_live_move_engine_and_celebrate_wiring` was updated to verify BOTH that legacy `MOVE_TIMELINES["HEADBUTT"]` preserves `headbutt_cock`/`headbutt_smash` AND that live `evaluate_move_frame("HEADBUTT", ...)` drives `mg_hb_cock`/`mg_hb_contact`.
- **Zero Gameplay Regressions Across Modes:** Verified across Singles, Tag Team, Royal Rumble (24-legend soak), Steel Cage, Ladder, Career Mode (IC & World ladders), Opening Scene, and WrestleFest Audio Fidelity (`19/19` suites passing).
