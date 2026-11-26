# High-Damage Grapple Repository Audit (`HIGH_DAMAGE_REPOSITORY_AUDIT.md`)

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Audit Date:** 2026-11-25  
**Scope:** Phase 1 & Phase 2 mandatory repository audit prior to activating Tier 3 (High Opponent Damage: `66%–100%`) across all 24 roster wrestlers.

---

## 1. Verified Prerequisite Baseline (Tiers 1 & 2)

Before editing any file for Tier 3:
- **Tier 1 (Low Damage `0%–<33%`):** `BODY SLAM` (54t/34), `BACKBREAKER` (65t/34+49), `DDT` (67t/31), `IRISH WHIP` (26t/18) — verified 5/5 GREEN via `tests/test_front_grapple_v2_gate.py`.
- **Tier 2 (Medium Damage `33%–<66%`):** `VERTICAL SUPLEX` (66t/34), `PILEDRIVER` (72t/36+49), `HEADBUTT` (30t/11), `IRISH WHIP` (shared 26t/18) — verified 5/5 GREEN via `tests/test_medium_damage_grapple_gate.py`, with 15 in-engine pairing contact sheets + 24-wrestler coverage proof captured & visually refined in `research/medium_grapple_v2/visual_qa/`.
- **Pre-High-Damage Graphics Lock:** Recorded SHA-256 checksums for all **306 existing PNG assets** in `assets/` (`research/high_damage_grapple_v2/pre_high_graphics_sha256.json`: 192 original/16-frame assets + 24 Step-1 `*_front_grapple_v2.png` + 24 Step-2 `*_medium_grapple_v2.png` + rings/portraits/props).

---

## 2. Architecture Inventory (Actual Codebase)

| Subsystem | Authoritative Source | Key Mechanics Verified |
|---|---|---|
| Fixed-Step Clock & Input | `src/sim_core.py` | 60 Hz (`FIXED_DT=1/60`), bounded 4-substep catch-up, discrete rising-edge `EdgeInputQueue` (`A/B/X/Y/RING/FIN/TAUNT/TARGET`), zero distinct logical `C` button (P1 key `C` maps to logical `X`). |
| Damage & Health | `src/main.py` (`Wrestler.damage`), `src/combat_rules.py` | Accumulated damage in `[0.0, 100.0]`; HUD energy `100 - damage`; knockdown duration scales continuously with damage. |
| Tier Selection & Snapshots | `src/grapple_moves_v2.py`, `src/moves.py` | Configurable `DamageTierConfig(medium_threshold=33.0, high_threshold=66.0, high_tier_active=...)`, immutable `MoveSelectionSnapshot` frozen once at command acceptance. |
| Paired Grapple Engine | `src/match_manager.py` (`Interaction`) | Shared 60 Hz tick clock, single-hit impact firing, optional soft secondary mat cue, early defender release (Irish Whip t=18), hit-stop synchronization, 3rd-party breakup safety, ring-edge anchor clamping (`clamp_interaction_anchor`), CPU parity across MASH/TIMING/choose. |
| Depth Sorting & Rendering | `src/main.py` (`render_frame_32`), `src/sprite_32bit.py` | 640×360 native 32-bit framebuffer (`1 native px = 2.0 world units`), ground shadow projected cleanly at `z=0`, depth sorted by `y` (`atk_in_front` shifts `±2.0` on Y cleanly!), lateral ring-plane depth supported via `TickPoseRow.atk_dy / vic_dy` (needed for Spinebuster & Neckbreaker rotational arcs!). |
| Audio & Callouts | `src/sfx.py`, `assets/audio_wrestlefest/` | 52 SHA-256 verified WrestleFest WAVs + 132 procedural fallbacks; `slam_heavy` (`wf_slam_heavy`), `slam` (`wf_slam`), `mat` (`wf_mat_thud`), `punch_3`, `lift`, `grab`, `whiff`, `bounce`, and announcer move callouts. |
| Sprite Sheets & Sidecars | `src/sprite_32bit.py`, `assets/` | `CACHE_VERSION=26` untouched; additive sidecars loaded via `cache_32bit/fg_v2/` (18 poses) and `cache_32bit/mg_v2/` (42 poses). Tier 3 adds `assets/<wid>_high_grapple_v2.png` (`6×7 = 42` poses) + sidecar cache `cache_32bit/hg_v2/`. |

---

## 3. Known Architecture Enhancement Needed for Tier 3

- **Lateral Depth Arc (`+L` / `atk_dy`, `vic_dy`) in `TickPoseRow`:** `TickPoseRow` currently passes `atk_dy=0.0, vic_dy=0.0` into `MoveFrameState`. Adding optional `atk_l: float = 0.0` and `vic_l: float = 0.0` fields on `TickPoseRow` (defaulting to `0.0` so all 7 existing low/medium moves stay bit-identical!) enables the **Rotating Spinebuster** and **Swinging Neckbreaker** to trace authentic, smooth lateral 2.5D rotational arcs in ring-plane projection without breaking draw order or teleporting!
- **Configurable High-Damage Move Defaults:**
  - `POWERBOMB`: `dmg = 6.6` (heaviest standard front-grapple move — above Piledriver `5.4` and safely below Signature Finishers `9.5–11.5`!)
  - `SPINEBUSTER`: `dmg = 6.0` (explosive high-tier power slam!)
  - `SWINGING NECKBREAKER`: `dmg = 5.6` (fast technical high-tier slam!)
  - `IRISH WHIP`: `dmg = 0.0` (identical shared `IRISH_WHIP_SPEC`!)
  - All exposed in configurable `HIGH_MOVE_DAMAGE_DEFAULTS` without modifying any existing low/medium/finisher damage or global balance!
