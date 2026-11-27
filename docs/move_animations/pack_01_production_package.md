# Pack 01 Production Package — Bread-and-Butter Basics (Moves 1–5)

**Engine Target:** *Front Page Sports: Pro Wrestling* (Python + `pygame-ce`, fixed `60 Hz` simulation, `640×360` 32-bit framebuffer upscaled `2×` to `1280×720`, `25` playable legends)  
**Architecture:** Synchronized `60 Hz` paired-move tick tables (`src/grapple_moves_v2.py`) + isolated additive sidecar sprite cache (`pack01_v2`)

---

## 1. Additive Sprite Sheet Layout (`assets/<id>_pack01_basics_v2.png`)

To preserve `CACHE_VERSION == 26` and keep all 330 baseline PNG SHA-256 hashes untouched, Pack 01 ships as an isolated additive sidecar sheet (`pack01_v2`) loaded by a dedicated sidecar disk cache (`assets/cache_32bit/p01_v2/<id>.json`).

### Unified Sheet Geometry & Reuse Audit
* **Cell Dimensions:** `128 × 128 px` per cell (provides horizontal clearance for extended lariat arms, wide hip-toss stances, and inverted mid-air flips without clipping the `~92px` standing baseline).
* **Grid Dimensions:** **6 Rows × 8 Columns = 48 cells total (`768 × 768 px`)**.
* **Reused Baseline Poses (Excluded from Sheet):** `idle`, `run`, `grapple_lock`, `hit_stagger`, `getup_rise`, `vic_mat_bounce`, `down`, and `rope_rebound` resolve directly to the shipped baseline sprite dictionary, saving 14 redundant cells across the 5 moves.
* **Unique Sidecar Poses Authored:** **44 active frames + 4 reserved expansion slots** (`R4C6`, `R4C7`, `R5C6`, `R5C7`) for future corner/rebound variants.
* **Pivot & Foot Baseline:** All standing/grounded poses anchor at `(64, 114)` (`x=64` horizontal center, `y=114` canvas contact line); airborne/inverted defender poses anchor at their center of mass `(64, 64)` so elevation translates directly from canvas height (`0px` = grounded).

### Row × Column Cell Map

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 | Col 5 | Col 6 | Col 7 |
|---|---|---|---|---|---|---|---|---|
| **R0: Knife-Edge Chop** | `chop_windup` *(Atk: lead shoulder back, open palm cocked behind ear)* | `chop_swing` *(Atk: torso snapping forward, white crescent smear)* | `chop_contact` *(Atk: palm slapping sternum, wide stance)* | `chop_follow` *(Atk: arm sweeping across opposite hip)* | `vic_chest_recoil` *(Def: sternum arched back, chin snapped up)* | `vic_chest_clutch` *(Def: hunched slightly, hands clutching pecs)* | `chop_corner_pin` *(Atk: tight corner-post chop follow-through)* | `vic_corner_recoil` *(Def: back pressed to turnbuckle, chest arched)* |
| **R1: Clothesline / Lariat** | `lariat_prep` *(Atk: sprinting lean, right arm cocked low/wide)* | `lariat_extend` *(Atk: rigid horizontal lariat arm, gold/white smear)* | `lariat_follow` *(Atk: heavy torso twist past impact plane)* | `lariat_brake` *(Atk: planted heel skid, knees bent, dust pose)* | `vic_lariat_whip` *(Def: throat/chest snapped back, feet kicking up)* | `vic_lariat_flip` *(Def: 180° inside-out mid-air inversion)* | `lariat_heavy_drive` *(Atk: powerhouse step-through lariat follow)* | `vic_lariat_spin` *(Def: corkscrew 270° flip for heavyweight lariat)* |
| **R2: Snapmare** | `snapmare_grab` *(Atk: three-quarter headlock over shoulder, hip turned)* | `snapmare_turn` *(Atk: dropping weight onto lead knee, tugging neck)* | `snapmare_pull` *(Atk: crouched pull guiding torso over shoulder)* | `snapmare_kneel` *(Atk: one-knee planted, hands releasing head)* | `vic_snap_lean` *(Def: bent forward at waist, neck trapped)* | `vic_snap_invert` *(Def: tucked somersault peak over shoulder)* | `vic_snap_seat` *(Def: seated upright on mat, stunned blink)* | `snapmare_ready` *(Atk: crisp pop-up ready stance facing seated foe)* |
| **R3: Arm Drag** | `armdrag_catch` *(Atk: two-hand wrist/arm trap stepping inside)* | `armdrag_drop` *(Atk: dropping hip/back toward canvas, pivot)* | `armdrag_pull` *(Atk: supine shoulder-roll throw pulling arm)* | `armdrag_sit` *(Atk: seated kip-up transition, one hand on mat)* | `vic_armdrag_lift` *(Def: weight pulled forward onto toes, off-balance)* | `vic_armdrag_arc` *(Def: horizontal airborne cartwheel/flip arc)* | `vic_armdrag_roll` *(Def: seated/rolling shoulder clutch post-bounce)* | `armdrag_kipup` *(Atk: mid-air kip-up spring back to feet)* |
| **R4: Hip Toss (Atk)** | `hiptoss_enter` *(Atk: deep underhook + far wrist clamp)* | `hiptoss_load` *(Atk: hips backed square into waist, knees loaded)* | `hiptoss_hurl` *(Atk: explosive hip pop + overhead arm whip)* | `hiptoss_follow` *(Atk: wide martial-arts base, eyes tracking slam)* | `hiptoss_reset` *(Atk: stepping back cleanly into neutral guard)* | `hiptoss_taunt_wrist` *(Atk: wrist-shake / hair-flip quick reset)* | `pad_r4c6` *(Reserved)* | `pad_r4c7` *(Reserved)* |
| **R5: Hip Toss (Def)** | `vic_hiptoss_load` *(Def: lifted onto heels across attacker's hip)* | `vic_hiptoss_apex` *(Def: vertical inverted handstand-like peak)* | `vic_hiptoss_drop` *(Def: descending horizontal back-first angle)* | `vic_hiptoss_impact` *(Def: flat supine mat crash, limbs splayed)* | `vic_hiptoss_slide` *(Def: skidding supine across canvas)* | `vic_hiptoss_groan` *(Def: supine back-arch recovery before `down`)* | `pad_r5c6` *(Reserved)* | `pad_r5c7` *(Reserved)* |

### Ready-to-Paste Image Generation Prompt

Substitute `<WRESTLER_APPEARANCE_AND_GEAR_DESCRIPTOR>` for each legend:

```text
2D retro arcade pixel art sprite sheet of <WRESTLER_APPEARANCE_AND_GEAR_DESCRIPTOR>, 6 rows by 8 columns (48 uniform 128x128 pixel cells, 768x768 total resolution), native 32-bit PS1 / Sega Saturn / Capcom CPS-2 arcade wrestling aesthetic, ~92px standing character scale, crisp 5-bit color shading with a hard 1px dark outline (#100E16), zero anti-aliasing, zero blur. Solid flat #FF00FF pure magenta background across the entire canvas with zero grid lines, zero borders, zero text, zero numbers, and zero ground shadows. Row 1 (Knife-Edge Chest Chop): [1] open-hand chop windup behind ear, [2] forward whipping chop with crisp white motion smear, [3] palm slap impact extended, [4] follow-through across hip, [5] defender arched backward clutching chest in pain, [6] defender hunched holding sternum, [7] tight corner-post chop follow-through, [8] defender pinned upright against turnbuckle recoiling. Row 2 (Running Lariat): [1] sprinting lean with right arm cocked low, [2] rigid horizontal lariat arm extended with gold-white motion smear, [3] heavy torso follow-through, [4] planted two-foot heel skid brake, [5] defender snapped backward off feet from throat lariat, [6] defender upside-down 180-degree mid-air flip, [7] powerhouse step-through lariat drive, [8] defender corkscrew 270-degree airborne spin. Row 3 (Snapmare): [1] three-quarter side headlock grip, [2] dropping weight onto front knee pulling head, [3] crouched over-shoulder snap pull, [4] kneeling release on one knee, [5] defender bent forward trapped in headlock, [6] defender tucked in mid-air somersault flip, [7] defender landing seated upright on mat stunned, [8] attacker crisp pop-up ready stance. Row 4 (Arm Drag): [1] two-hand wrist catch stepping in, [2] dropping hip low to pivot, [3] rolling onto back pulling opponent's arm, [4] seated transition hand on mat, [5] defender pulled off-balance onto toes, [6] defender airborne horizontal flip arc, [7] defender rolling holding shoulder, [8] attacker mid-air kip-up recovery. Row 5 (Hip Toss Attacker): [1] underhook and wrist lock entry, [2] hips loaded deep under opponent's waist with bent knees, [3] explosive upward hip launch, [4] wide planted martial-arts follow-through stance, [5] stepping back to neutral stance, [6] quick wrist-shake reset, [7] empty magenta cell, [8] empty magenta cell. Row 6 (Hip Toss Defender): [1] lifted onto tiptoes over hip, [2] vertical inverted upside-down apex, [3] descending horizontal back-first drop, [4] flat back mat slam impact, [5] supine horizontal slide on mat, [6] supine back-arch pain sell, [7] empty magenta cell, [8] empty magenta cell.
```

---

## 2. 60 Hz Synchronized Tick Timelines

### Engine Coordinate Convention (`src/grapple_moves_v2.py`)
> **Calibration Note:** In `src/grapple_moves_v2.py`, `TickKey` uses `(Forward, Up/Z, Lateral/Y)` where **`U` = vertical lift above mat (`z`)** and **`L` = lateral depth (`dy`)**. The tables below preserve the Pack 01 authored `(F, Depth, Lift)` numbers and map cleanly into `TickKey(atk_f, atk_u=Lift, atk_l=Depth)` when compiled into Python.

### Move 1: Knife-Edge Chest Chop (`24 ticks` / `0.40s`)
* **Primary Impact Tick:** `t = 9` (active hitbox window `09–12`; corner variant overrides defender `F` lock to `+30` against turnbuckle).

| Ticks | Attacker Pose | Defender Pose | Atk `(F, Depth, Lift)` | Def `(F, Depth, Lift)` | Atk Front | Grip Anchor | Trail | Audio / FX Cue Schedule |
|---:|---|---|---|---|---|---|---|---|
| `00–05` | `chop_windup` | `idle` | `(0, 0, 0)` -> `(-4, 0, 0)` | `(+34, 0, 0)` | `True` | `NONE` | `False` | `t=0`: subtle cloth cue |
| `06–08` | `chop_swing` | `idle` | `(-4, 0, 0)` -> `(+8, 0, 0)` | `(+34, 0, 0)` | `True` | `NONE` | `Atk` | `t=6`: `whiff` |
| `09–12` | `chop_contact` | `vic_chest_recoil` | `(+10, 0, 0)` | `(+36, 0, 0)` -> `(+42, 0, 0)` | `True` | `sternum` (`h_scale=0.85`) | `Atk` | **`t=9` (IMPACT):** `chop` + white spark burst + sweat droplets; Flair/corner `"WOOO!!"` |
| `13–17` | `chop_follow` | `vic_chest_clutch` | `(+10, 0, 0)` -> `(+4, 0, 0)` | `(+42, 0, 0)` -> `(+46, 0, 0)` | `True` | `NONE` | `False` | `t=14`: `impact_grunt` |
| `18–23` | `idle` | `hit_stagger` | `(+4, 0, 0)` -> `(0, 0, 0)` | `(+46, 0, 0)` | `True` | `NONE` | `False` | `t=23`: `0px` exit handoff to `idle` / `hit` (`+46px` separation) |

### Move 2: Running Clothesline / Lariat (`32 ticks` / `0.53s`)
* **Primary Impact Tick:** `t = 10` (active sweeping hitbox `10–17`; powerhouse/super-heavy variant substitutes `lariat_heavy_drive` + `vic_lariat_spin` and extends `Def F` slide to `+108`).

| Ticks | Attacker Pose | Defender Pose | Atk `(F, Depth, Lift)` | Def `(F, Depth, Lift)` | Atk Front | Grip Anchor | Trail | Audio / FX Cue Schedule |
|---:|---|---|---|---|---|---|---|---|
| `00–05` | `run` | `idle` / `rope_rebound` | `(-64, 0, 0)` -> `(-22, 0, 0)` | `(+24, 0, 0)` | `True` | `NONE` | `False` | `t=0, 3`: `step` |
| `06–09` | `lariat_prep` | `idle` | `(-22, 0, 0)` -> `(+4, 0, 0)` | `(+24, 0, 0)` | `True` | `NONE` | `Atk` | `t=7`: `whiff` |
| `10–17` | `lariat_extend` | `vic_lariat_whip` | `(+4, 0, 0)` -> `(+38, 0, 0)` | `(+24, 0, 0)` -> `(+54, 0, +28)` | `True` | `collarbone` (`h_scale=0.90`) | `Both` | **`t=10` (IMPACT):** `punch_3` + `impact_grunt_heavy`; gold/white lariat smear + hit flash |
| `18–23` | `lariat_follow` | `vic_lariat_flip` | `(+38, 0, 0)` -> `(+56, 0, 0)` | `(+54, 0, +28)` -> `(+78, 0, +34)` -> `(+88, 0, +10)` | `True` | `NONE` | `Def` | `t=18`: `dive_whoosh` (`180°` / `270°` heavy) |
| `24–27` | `lariat_brake` | `vic_mat_bounce` | `(+56, 0, 0)` -> `(+62, 0, 0)` | `(+88, 0, +10)` -> `(+94, 0, 0)` -> `(+96, 0, +8)` | `True` | `NONE` | `False` | **`t=24` (MAT):** `slam` + mat bounce (`95.0`) + dual dust bursts |
| `28–31` | `idle` | `down` | `(+62, 0, 0)` | `(+96, 0, +8)` -> `(+98, 0, 0)` | `True` | `NONE` | `False` | `t=31`: `0px` exit handoff (`Atk F=+62`, `Def F=+98`, `z=0`) |

### Move 3: Snapmare (`42 ticks` / `0.70s`)
* **Primary Impact Tick:** `t = 23` (mat landing; defender transitions cleanly from `vic_snap_seat` into supine `down` with `0px` vertical drop).

| Ticks | Attacker Pose | Defender Pose | Atk `(F, Depth, Lift)` | Def `(F, Depth, Lift)` | Atk Front | Grip Anchor | Trail | Audio / FX Cue Schedule |
|---:|---|---|---|---|---|---|---|---|
| `00–06` | `snapmare_grab` | `grapple_lock` | `(0, 0, 0)` -> `(+4, -2, 0)` | `(+28, 0, 0)` -> `(+20, -2, 0)` | `True` | `collar` | `False` | `t=3`: `grab` |
| `07–14` | `snapmare_turn` | `vic_snap_lean` | `(+4, -2, 0)` -> `(+6, -4, 0)` | `(+20, -2, 0)` -> `(+10, -2, +16)` | `True` | `shoulder` | `False` | `t=9`: `impact_grunt` |
| `15–22` | `snapmare_pull` | `vic_snap_invert` | `(+6, -4, 0)` | `(+10, -2, +16)` -> `(+26, 0, +58)` -> `(+46, 0, +24)` | `False` | `collar` | `Def` | `t=15`: `whiff` |
| `23–27` | `snapmare_kneel` | `vic_snap_seat` | `(+6, -4, 0)` -> `(+4, 0, 0)` | `(+46, 0, +24)` -> `(+54, 0, 0)` -> `(+56, 0, +6)` | `True` | `NONE` | `False` | **`t=23` (IMPACT):** `mat` + mat bounce (`55.0`) + crisp dust puff |
| `28–35` | `snapmare_ready` | `vic_snap_seat` | `(+4, 0, 0)` -> `(0, 0, 0)` | `(+56, 0, +6)` -> `(+58, 0, 0)` | `True` | `NONE` | `False` | `t=28`: `step` (pop-up) |
| `36–41` | `idle` | `down` | `(0, 0, 0)` | `(+58, 0, 0)` | `True` | `NONE` | `False` | `t=41`: `0px` exit handoff (`Atk F=0`, `Def F=+58`, `z=0`) |

### Move 4: Arm Drag (`44 ticks` / `0.73s`)
* **Primary Impact Tick:** `t = 24` (mat crash; defender arcs over attacker's supine hip to `F = +82`, rolling to `F = +86` with `0px` snap).

| Ticks | Attacker Pose | Defender Pose | Atk `(F, Depth, Lift)` | Def `(F, Depth, Lift)` | Atk Front | Grip Anchor | Trail | Audio / FX Cue Schedule |
|---:|---|---|---|---|---|---|---|---|
| `00–06` | `armdrag_catch` | `run` / `grapple_lock` | `(0, 0, 0)` -> `(+6, +4, 0)` | `(+30, 0, 0)` -> `(+18, +2, 0)` | `True` | `wrist` | `False` | `t=4`: `grab` |
| `07–15` | `armdrag_drop` | `vic_armdrag_lift` | `(+6, +4, 0)` -> `(+12, +6, 0)` | `(+18, +2, 0)` -> `(+14, +2, +22)` | `False` | `wrist` | `False` | `t=10`: `step` (hip drop) |
| `16–23` | `armdrag_pull` | `vic_armdrag_arc` | `(+12, +6, 0)` -> `(+14, +4, 0)` | `(+14, +2, +22)` -> `(+48, 0, +66)` -> `(+76, 0, +22)` | `False` | `wrist` | `Def` | `t=16`: `whiff` |
| `24–29` | `armdrag_sit` | `vic_mat_bounce` | `(+14, +4, 0)` -> `(+10, +2, 0)` | `(+76, 0, +22)` -> `(+82, 0, 0)` -> `(+84, 0, +10)` | `True` | `NONE` | `False` | **`t=24` (IMPACT):** `slam` + mat bounce (`75.0`) + dust puff; Irish-Whip counter: `crowd_pop(0.35)` |
| `30–36` | `armdrag_kipup` | `vic_armdrag_roll` | `(+10, +2, 0)` -> `(+6, 0, +18)` -> `(+4, 0, 0)` | `(+84, 0, +10)` -> `(+86, 0, 0)` | `True` | `NONE` | `Atk` | `t=32`: `whiff` |
| `37–43` | `idle` | `down` | `(+4, 0, 0)` -> `(0, 0, 0)` | `(+86, 0, 0)` | `True` | `NONE` | `False` | `t=43`: `0px` exit handoff (`Atk F=0`, `Def F=+86`, `z=0`) |

### Move 5: Hip Toss — *Dedicated 60 Hz v2 Upgrade* (`46 ticks` / `0.77s`)
* **Primary Impact Tick:** `t = 28` (mat slam; exact terminal alignment `Atk F = +24`, `Def F = -86` behind/across attacker's hip with `0px` exit jump).

| Ticks | Attacker Pose | Defender Pose | Atk `(F, Depth, Lift)` | Def `(F, Depth, Lift)` | Atk Front | Grip Anchor | Trail | Audio / FX Cue Schedule |
|---:|---|---|---|---|---|---|---|---|
| `00–05` | `hiptoss_enter` | `grapple_lock` | `(0, 0, 0)` -> `(+8, -2, 0)` | `(+28, 0, 0)` -> `(+20, -2, 0)` | `True` | `wrist` | `False` | `t=4`: `grab` |
| `06–14` | `hiptoss_load` | `vic_hiptoss_load` | `(+8, -2, 0)` -> `(+16, -2, 0)` | `(+20, -2, 0)` -> `(+12, -2, +26)` | `True` | `waist` | `False` | `t=13`: `lift` |
| `15–20` | `hiptoss_hurl` | `vic_hiptoss_apex` | `(+16, -2, 0)` -> `(+20, 0, 0)` | `(+12, -2, +26)` -> `(-24, 0, +84)` | `False` | `wrist` | `Def` | `t=16`: `whiff` |
| `21–26` | `hiptoss_hurl` | `vic_hiptoss_drop` | `(+20, 0, 0)` -> `(+24, 0, 0)` | `(-24, 0, +84)` -> `(-74, 0, +24)` | `True` | `NONE` | `Def` | `t=22`: `dive_whoosh` |
| `27–31` | `hiptoss_follow` | `vic_hiptoss_impact` | `(+24, 0, 0)` | `(-74, 0, +24)` -> `(-82, 0, 0)` | `True` | `NONE` | `False` | **`t=28` (IMPACT):** `slam` + shockwave ring + dust burst |
| `32–38` | `hiptoss_reset` | `vic_mat_bounce` | `(+24, 0, 0)` | `(-82, 0, 0)` -> `(-85, 0, +12)` -> `(-86, 0, 0)` | `True` | `NONE` | `False` | **`t=32` (BOUNCE):** `bounce` (`105.0`) + secondary dust puff |
| `39–45` | `idle` | `down` | `(+24, 0, 0)` | `(-86, 0, 0)` | `True` | `NONE` | `False` | `t=45`: `0px` exit handoff (`Atk F=+24`, `Def F=-86`, `z=0`) |

---

## 3. Codebase-Calibrated Combat Tuning (`src/moves.py` 0–100 Scale)

| Move ID | Input Trigger | Engine DMG (`0–100` scale) | Stamina Cost | Momentum Gain | Limb Wear Zone & Delta | Knockdown / State Outcome |
|---|---|---:|---:|---:|---|---|
| `KNIFE-EDGE CHOP` | Close Strike / Corner Strike | `2.2` (`2.8` Corner) | `4.0` | `+3.0` (`+5.0` Flair/Corner) | `torso`: **`+4.0`** | Standing `hit`; knockdown (`fall`) on 3rd consecutive chop or `limb_torso >= 65` |
| `RUNNING LARIAT` | Running `A` / Rebound Strike | `4.2` (`5.0` Heavy Flip) | `9.0` | `+6.0` | `head`: **`+6.5`** | High-arc knockdown (`fall` -> `down`); `power >= 1.12` triggers `lariat_heavy_drive` + `vic_lariat_spin` |
| `SNAPMARE` | Low Front Grapple (Tech/Agile) | `3.0` | `6.0` | `+4.0` | `head`: **`+4.5`** | Seated/supine `down` (short stun — fast setup for ground drops); gated off for `super_heavy` |
| `ARM DRAG` | Running Counter / Agile Grapple | `3.2` (`3.8` Counter) | `7.0` | `+6.0` (`+9.0` Face Counter) | `torso`: **`+3.5`** | High-momentum tumble `down`; `cruiser` & agile `heavy` only |
| `HIP TOSS` (v2) | Front Grapple / Running Counter | `3.5` | `8.0` | `+5.5` | `torso`: **`+4.0`** | Back-flat slam (`down`, `-86px` positional reversal); non-`super_heavy` vs `super_heavy` requires `power >= 1.12` |

### Codebase Integration Notes (Reconciled with `src/sprite_32bit.py` & `src/roster.py`)
1. **Sidecar Cache Path:** Store compiled Pack 01 atlases under `assets/cache_32bit/p01_v2/` (`PACK01_V2_CACHE_VERSION = 1`), matching `fg_v2/`, `mg_v2/`, `hg_v2/`, and `cg_v2/`, keeping `CACHE_VERSION == 26` strictly unchanged.
2. **Roster Stats:** `src/roster.py` stores `power` as a multiplier (`0.96`–`1.30`) and `speed` as (`0.82`–`1.10`), so powerhouse lariat flip-bump gates on `power >= 1.12` or `weight_class == "super_heavy"`.
3. **Graceful Missing-Sheet Fallback:** Any legend without `assets/<id>_pack01_basics_v2.png` falls back cleanly to existing baseline/v2 poses (`punch`, `hit`, `fall`, `hiptoss_hurl`, `vic_mat_bounce`, `down`) so you can roll out art sheets 1 legend at a time!
