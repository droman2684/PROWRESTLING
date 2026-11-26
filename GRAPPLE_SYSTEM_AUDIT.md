# Grapple System Audit (`GRAPPLE_SYSTEM_AUDIT.md`)

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Audit Date:** 2026-11-25  
**Scope:** Mandatory repository analysis prior to implementing Tier-2 Medium Opponent Damage Grapple Moves (`medium_damage_grapple_spec.md`).

---

## 1. Engine & Simulation Architecture

- **Runtime & Rendering:** Python 3.13.13 / `pygame-ce 2.5.8`, 1280×720 display scaled cleanly from a 640×360 32-bit arcade framebuffer (`1 native pixel = 2.0 world units`).
- **Authoritative Simulation Clock (`src/sim_core.py`):** Fixed **60 Hz** (`FIXED_DT = 1/60 s`) deterministic accumulator (`FixedStepClock`) with bounded catch-up (`MAX_SUBSTEPS = 4`) and separated gameplay (`SimRNGHub.sim`) vs cosmetic (`SimRNGHub.fx`) RNG streams.
- **Hit-Stop Synchronization (`src/main.py`):** When `sim.hit_stop > 0.0`, the entire simulation tick—including all `Interaction` paired timers—pauses simultaneously, so paired animations and one-shot impact events never desynchronize or double-fire.

---

## 2. Controller Input Handling & `C` vs `X` Resolution

Inspected `src/sim_core.py` (`ActionEdge`, `EdgeInputQueue`, `DEFAULT_INPUT_CONFIG`, `InputBindings`):

- **Discrete Edge Queue:** All face/action buttons enter via `KEYDOWN` / `JOYBUTTONDOWN` rising edges stamped with `(player, btn, sx, sy, tick)` into `EdgeInputQueue`. Holding a button never emits repeated edges.
- **Actual Logical Actions:** The engine defines four face-button logical actions: **`A`**, **`B`**, **`X`**, **`Y`** (plus `RING`, `FIN`, `TAUNT`, `TARGET`, `GUARD`). There is **no distinct logical `C` action**.
- **Exact Physical Bindings (`DEFAULT_INPUT_CONFIG`):**
  - Gamepad: `A=0`, `B=1`, `X=2`, `Y=3`.
  - P1 Keyboard: `A=[Z, J]`, `B=[X, K]`, **`X=[C, G]`**, `Y=[Y, Space]`.
  - P2 Keyboard: `A=[KP1, ,]`, `B=[KP2, .]`, `X=[KP0, ;]`, `Y=[KP3, /]`.
- **Spec §1 `C` Clarification Decision:** Because no separate logical `C` action exists (and P1 keyboard key `C` already maps to logical `X`), Medium-Damage **Headbutt** is bound cleanly to logical **`X`** inside the data-driven tier lookup table (`DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"]["X"] = "HEADBUTT"`). Low-tier `X` (`DDT`) and all non-grapple `X` behaviors (grapple initiation, pin cover, cage yank, Rumble rope elimination) remain completely unchanged.

---

## 3. Damage & Health Representation

Inspected `src/main.py` (`Wrestler`), `src/combat_rules.py`, and `src/grapple_moves_v2.py`:

- **Scale:** Health is represented as **accumulated damage `Wrestler.damage`** in **`[0.0, 100.0]`** (HUD energy = `100.0 - damage`).
- **Existing Tier Helpers (`src/grapple_moves_v2.py`):** Previously contained Step-1 placeholder helper `classify_damage_tier()` with thresholds `35.0 / 70.0` (`LIGHT` / `MEDIUM` / `HEAVY`), but default `resolve_front_grapple_move()` always returned the Step-1 low-tier table (`BODY SLAM / BACKBREAKER / DDT / IRISH WHIP`) unless a wrestler had an explicit `grapple_loadout` override.
- **Required Update:** Activate configurable accumulated-damage thresholds (`medium_threshold = 33.0`, reserved `high_threshold = 66.0` via `DamageTierConfig`) inside `grapple_moves_v2.py`:
  - `0.0 <= damage < 33.0` → Low tier (`BODY SLAM`, `BACKBREAKER`, `DDT`, `IRISH WHIP`).
  - `33.0 <= damage < 66.0` → Medium tier (`VERTICAL SUPLEX`, `PILEDRIVER`, `HEADBUTT`, `IRISH WHIP`).
  - `damage >= 66.0` → Reserved High tier, routing cleanly to the Medium-Damage move set until a High-Damage move set is specified.

---

## 4. Grapple State Machine & AI Parity

Inspected `src/match_manager.py` (`Interaction`, `MatchManager`) and `src/ai_brain.py`:

- **Lifecycle:** `approach` (chest clash) → `mash` (MASH tug-of-war or TIMING sweet-spot contest) → `choose` (attacker control window) → `throw` (authoritative 60 Hz paired tick engine) → normal state handoff.
- **Command Acceptance Sites (all route through `resolve_grapple_move` → `resolve_front_grapple_move`):**
  1. `Interaction._resolve_timing_contest` (line 443)
  2. `Interaction._apply_contest_batch` MASH live-threshold (line 518)
  3. `Interaction.on_button` (`choose` phase, line 714)
  4. `Interaction.update` CPU `choose` phase (line 1316) — plus timeout fallback (line 1326, updated from hardcoded `"BODY SLAM"` to tier-resolved `"A"`).
- **AI Parity:** Both CPU MASH/TIMING contest inputs (`match_manager.py:1261-1280`) and CPU `choose` selection (`match_manager.py:1316-1324`) pass `target_damage=loser.damage` through the exact same `resolve_grapple_move()` function as human inputs.
- **Snapshot Immutability Gap to Close:** `Interaction.start_throw()` sets `self.move_name` once, but lacks an explicit immutable `MoveSelectionSnapshot` struct recording `(move_id, input_btn, defender_damage_at_accept, resolved_tier, attacker_id, defender_id, facing, anchor_xy, accept_tick)`. We will add this immutable snapshot and verify mid-animation damage changes never alter the active move.
- **HUD Readability Gap to Close:** `Interaction.draw_ui()` (`choose` phase, line 1707) already resolves button prompts dynamically by `loser.damage`, whereas the MASH-phase `"MOVE READY!"` pill (line 1686) hardcoded low-tier labels. Updating it to reflect the opponent's live tier keeps on-screen prompts accurate.
- **MASH Live-Threshold Parity:** In MASH mode (`match_manager.py:524-530`), `PILEDRIVER` previously had `MOVE_DEFS["PILEDRIVER"]["tier"] == "heavy"` (`req_lead = 0.84` vs `0.62` for `BACKBREAKER`). Preserving `req_lead` parity or documenting exact thresholds ensures reliable medium-tier execution without altering grapple win probabilities.

---

## 5. Animation Engine & Existing Sprite Asset Baseline

Inspected `src/sprite_32bit.py`, `src/grapple_moves_v2.py`, `src/front_grapple_v2_synth.py`, `src/grapple16_synth.py`, and `assets/`:

- **Baseline Graphics Inventory:** Recorded pre-implementation SHA-256 checksums for **all 282 existing PNG files** in `assets/` to `research/medium_grapple_v2/pre_implementation_graphics_sha256.json` (includes all 192 original/16-frame assets + 24 Step-1 `*_front_grapple_v2.png` + rings/portraits/props).
- **Zero-Modification Guarantee:** `CACHE_VERSION = 26` and all 282 existing PNG files remain **byte-for-byte untouched**.
- **Existing Reusable Poses (verified on all 24 wrestlers):** `grapple_lock`, `facelock`, `vic_facelocked`, `scoop_crouch`, `down`, `vic_mat_bounce`, `getup_elbow`, `getup_knee`, `getup_push`, `getup_rise`, `idle`, `hit`, `dizzy`, `fg_whip_wrist`, `fg_vic_whip_turn`, `whip_pull`, `whip_hurl`.
- **Missing Dedicated Poses for Medium-Tier Moves:**
  - **Vertical Suplex (66 ticks):** Needs dedicated attacker crouch, mid-lift, upright facelock apex, 3 backward-fall angles, back impact recoil, side roll; and defender toe-off, diagonal lift, near-inverted, full vertical inverted apex, and 3 backward descent angles (15 new poses).
  - **Piledriver (72 ticks, classic seated front-facing):** Needs dedicated attacker wide crouch, mid-lift, tight chest-hugging inverted apex (distinct from Suplex), 3 seated-drop angles, crisp seated landing impact, seated hand release, turn/hand-plant; and defender folded-between-thighs, toe-off, diagonal inverted, bent-knee inverted apex, plunge compression, staged protected impact (zero mat penetration), legs tip-away, diagonal roll-out, and back-down roll (18 new poses).
  - **Grapple Headbutt (30 ticks):** Needs dedicated attacker shoulder grip, backward wind-up/cock, rapid lunge intermediate, forehead contact, and recoil; and defender upright restrained hold, impact head-snap recoil, stagger step 1, and stagger step 2 (9 new poses).
  - **Total Additive New Poses:** **42 dedicated native poses** packed cleanly into a 6×7 additive chroma-green sheet (`assets/<wid>_medium_grapple_v2.png`, `1568×1260`) per wrestler across all 24 wrestlers, with native-pixel anatomical contact anchors loaded via sidecar cache `assets/cache_32bit/mg_v2/`.

---

## 6. Unresolved Assumptions & Explicit Configuration Decisions

1. **Damage Thresholds:** `medium_threshold = 33.0%`, reserved `high_threshold = 66.0%` (stored in configurable `DamageTierConfig`).
2. **C-to-X Mapping:** Logical `X` (physical keyboard `C`/`G`, gamepad `X`) executes Headbutt at medium+ opponent damage; isolated in `DEFAULT_TIER_GRAPPLE_LOADOUTS`.
3. **Move Damage Defaults (reusing existing equivalent `MOVE_DEFS` values):**
   - `VERTICAL SUPLEX`: `4.0` (matches existing `SUPLEX`)
   - `PILEDRIVER`: `5.4` (matches existing `PILEDRIVER`)
   - `HEADBUTT`: `3.2` (matches existing `HEADBUTT`)
   - `IRISH WHIP`: `0.0` (identical shared `IRISH_WHIP_SPEC`)
4. **WrestleFest Audio Callouts:** Add `"VERTICAL SUPLEX": "call_suplex"` alongside existing `"PILEDRIVER": "call_piledriver"` in `src/sfx.py` so the recovered WrestleFest announcer calls out both moves cleanly on impact.
