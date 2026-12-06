# Hybrid HD-2D — Complete Move & Paired-Move Audit & Implementation Plan

## 1. Executive Summary

| Category | Total in Game | Currently Baked in Hybrid HD-2D | Missing / Collapsed |
| :--- | :---: | :---: | :---: |
| **Standing & Running Strikes (`STRIKE_LIBRARY`)** | 23 (20 in `movesets.py`) | 7 | **16 missing/collapsed** |
| **Solo States (Ground, Defense, Ropes, Top-Rope, Cage)** | 19 | 8 (`idle, walk, run, hit, fall, down, getup, taunt`) | **11 missing/collapsed** |
| **Paired Grapple / Throw Families (`75 MOVE_DEFS`)** | 9 distinct families (75 moves) | 2 (`bodyslam`, `suplex`) | **7 families missing** |
| **Paired Submissions (`hold_poses`)** | 4 distinct hold families (8 holds) | 0 (falls back to `idle`!) | **4 families missing** |
| **Paired Lock-up, Pin, Pull-Up & Irish Whip** | 4 | 2 (`tie`, `pin`) | **2 missing (`pull_up`, `irish_whip`)** |
| **Referee Animations** | 12 states | 5 (`idle, walk, run, slap_down, kneel`) | **7 missing (`slap_up, sub_check, count_out, rope_break, bell, victory, hit`)** |

---

## 2. Exact Gap Breakdown

### A. Solo Strikes (`render3d/strike_library.py` & `movesets.py`)
- **Baked today (7):** `jab`, `straight_punch`, `right_hook`, `big_boot`, `running_lariat`, `dropkick`, `standing_stomp`.
- **Missing / collapsed (16):**
  - Punches & Upper-body: `left_hook`, `body_punch`, `backhand_chop`, `forearm_smash`, `uppercut`, `overhead_club`, `open_hand_slap`, `knee_lift`.
  - Kicks: `front_kick`, `low_kick`, `side_kick`, `roundhouse_kick`, `superkick`, `running_big_boot`.
  - Running specials: `flying_forearm`, `running_spear`.

### B. Solo States (Defense, Ground, Ropes, Aerial, Cage)
- **Missing / collapsed (11):**
  - `block` (guard stance)
  - `dizzy` & `corner_stun` (groggy stagger)
  - `rope_brace` (leaning into ropes before rebound)
  - `body_hit` (midsection gut-shot reaction)
  - Ground attacks: `elbow_drop`, `leg_drop`, `knee_drop`, `fist_drop` (already authored in `move_poses.drop_pose` + `elbow_drop` LiveRig clip!)
  - Aerial & Cage: `top_rope`, `dive`, `cage_climb`, `cage_top`

### C. Paired Moves (`75 MOVE_DEFS` + Submissions + Pins + Pull-Ups + Irish Whips)
- **Why N×N Paired Baking Doesn't Scale:**
  - Baking `(Hogan + Vader)` together in one sprite works for 1 matchup, but across **28 legends** (`28 × 27 = 756` pairs), N×N pair baking would require **100,000+ sprites** and gigabytes of disk.
- **The Clean O(N) Architecture (Using `move_poses.py` + `move_engine.py` Directly):**
  - `src/render3d/move_poses.py` ALREADY classifies all 455 pose names across all **75 `MOVE_DEFS`** into **11 attacker pose classes** (`atk_grip`, `atk_lift`, `atk_bridge`, `atk_sit`, `atk_kneel`, `atk_cover`, `atk_strike`, `atk_strike_kick`, `atk_air`, `atk_climb`, `atk_taunt`) and **10 victim pose classes** (`vic_upright`, `vic_bent`, `vic_lifted`, `vic_horizontal`, `vic_inverted`, `vic_arc`, `vic_seated`, `vic_kneel`, `vic_down`, `vic_down_face`) — PLUS `hold_poses` (all submissions), `cover_poses` (pins), `pull_poses` (pull-ups), and `arc_tilt` (airborne rotation)!
  - Instead of baking N² pairs, **each wrestler bakes ONLY their own O(N) library**:
    1. All **23 strikes** (8 directions)
    2. All **19 solo states** (8 directions)
    3. All **9 paired throw/slam attacker & victim pose classes** + **4 submission hold poses** (`sharpshooter/crab`, `sleeper`, `camel_clutch`, `ankle_lock`) + **collar-and-elbow `tie`** + **`pin_atk/pin_vic`** + **`pull_atk/pull_vic`** + **`whip_pull/whip_hurl`**!
  - At runtime during ANY paired move (`grapple`, `throw`, `submission`, `pin`, `pull_up`, `whip`), `hybrid_hd2d` reads the exact 3D world positions `(ax, ay, az)` and `(vx, vy, vz)` from `sim` / `move_engine` and draws **Wrestler A's attacker billboard** and **Wrestler B's victim billboard** at those exact 3D coordinates (with exact `arc_tilt` airborne rotation for suplexes, powerbombs, DDTs, piledrivers, and slams!).
  - **Bonus:** Works automatically for **all 75 `MOVE_DEFS`**, **all 59 signature finishers**, **all 8 submissions**, and **all 28 × 28 = 784 roster matchups** with zero N² explosion!

---

## 3. Implementation Plan

1. **Phase A — Upgrade `tools/bake_hybrid_hd2d.py` to Full O(N) Move Coverage:**
   - Bake all **23 `STRIKE_LIBRARY` strikes** + all **19 solo states** + **all 11 `ATK` & 10 `VIC` paired-move classes** + **4 submission hold classes** + **`tie`, `pin`, `pull_up`, `whip`** + **all 12 Referee states** for Hogan, Vader, and Referee (~2 minutes total).
2. **Phase B — Wire Complete Move & Paired-Move Dispatcher in `hybrid_hd2d_demo.py`:**
   - Drive every strike from `w.live_strike_id` (`23/23` exact matches).
   - Drive every paired throw (`75/75` `MOVE_DEFS` + all finishers) from `move_poses.classify(mf.atk_pose, "atk")` & `move_poses.classify(mf.vic_pose, "vic")` + `move_poses.arc_tilt(move_name, progress)` at exact 3D world coordinates!
   - Drive every submission (`SHARPSHOOTER`, `BOSTON CRAB`, `SLEEPER`, `FIGURE-FOUR`, `CAMEL CLUTCH`), pin cover, pull-up, Irish whip, ground drop (`elbow_drop`, `leg_drop`, `knee_drop`, `fist_drop`), top-rope dive, and cage climb cleanly.
3. **Phase C — Automated 100%-Move Coverage Gate + Multi-Move Visual Contact Sheet:**
   - Write a verification gate asserting **0 fallback/missing clips** across all 23 strikes, all 24 `movesets.py` grapples, all 8 submissions, pin, pull-up, Irish whip, ground drops, and all 12 referee states, plus capture a visual contact sheet of 8 key moves (Lock-Up, Suplex, Powerbomb, DDT, Piledriver, Sharpshooter, Pin Cover, Big Boot) to verify alignment!
4. **Phase D — Scale to Full 28-Legend Roster & Integrate into `EmpireProWrestling.exe`:**
   - Once Hogan vs. Vader looks 100% locked in, batch-bake all 28 legends and add a `RENDERER: 3D LIVE / HYBRID HD-2D` toggle directly in `exhibition3d.py` so Dan can play **every mode** (Exhibition, Title Ladder, Royal Rumble, Steel Cage, HIAC, Federation) in Hybrid HD-2D!
