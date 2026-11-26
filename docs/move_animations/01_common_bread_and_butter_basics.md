# Move Animation Pack 01 — Most Common Bread-and-Butter Basics (Moves 1–5)

These **5 moves appear in virtually every wrestling match ever worked** — from opening chain wrestling to mid-match comebacks. Animating these first delivers the highest visual impact per frame across the entire 25-legend roster.

---

## 1. Knife-Edge Chest Chop

- **Category:** Standing Strike / Corner Strike (Universal, Signature for Flair / Bret / Sting)
- **Match Frequency:** Very High (8–15× per match)
- **Eligible Roster:** All weight classes (`cruiser`, `heavy`, `super_heavy`); special `"WOOO!!"` crowd callout for Ric Flair & technicians
- **Limb Wear Zone:** `torso` (`+4.0` wear) | **Outcome:** Standing chest recoil (non-knockdown unless 3rd hit or corner stun)
- **Target Timing (60 Hz):** `24 ticks` (`0.40s`) — Anticipation `0–5`, Whip-Swing `6–8`, Impact `9–12`, Follow-Through/Recovery `13–23`

### Keyframe Breakdown (6 Attacker + 3 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Windup | `00–05` | `chop_windup` | `idle` | Lead shoulder drops back; open palm cocks wide behind ear |
| Whip Swing | `06–08` | `chop_swing` | `idle` | Torso snaps forward; sharp white crescent motion smear |
| **Impact** | `09–12` | `chop_contact` | `vic_chest_recoil` | Open palm slaps sternum; defender arches chest back, head snaps up |
| Follow-Through | `13–17` | `chop_follow` | `vic_chest_clutch` | Attacker arm sweeps across waist; defender briefly clutches chest |
| Recovery | `18–23` | `idle` | `hit_stagger` | Clean return to stance; corner variant keeps defender pinned to buckle |

- **Audio & FX:** `chop` crisp slap SFX, burst of white hit sparks + light sweat droplets at sternum height, subtle crowd `"WOOO!"` pop on corner chops.

---

## 2. Running Clothesline / Lariat

- **Category:** Running / Rope-Rebound Strike (Universal Comeback Staple)
- **Match Frequency:** Very High (6–12× per match)
- **Eligible Roster:** All 25 legends (heavyweight/powerhouse lariat variant adds extra knockback flip!)
- **Limb Wear Zone:** `head` (`+6.5` wear) | **Outcome:** High-arc knockdown (`fall` -> `down`)
- **Target Timing (60 Hz):** `32 ticks` (`0.53s`) — Sprint Approach `0–5`, Arm Extension `6–9`, Active Lariat Window `10–17`, Deceleration `18–31`

### Keyframe Breakdown (6 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Sprint Lean | `00–05` | `run` | `idle` / `rope_rebound` | Full forward sprint leaning into the charge |
| Arm Cock | `06–09` | `lariat_prep` | `idle` | Right arm draws slightly low and wide before snapping level |
| **Impact Sweep** | `10–17` | `lariat_extend` | `vic_lariat_whip` | Rigid straight arm across upper chest/throat; defender's feet fly upward |
| Flip-Over Sell | `18–23` | `lariat_follow` | `vic_lariat_flip` | Defender rotates 180° inside-out mid-air (classic Stan Hansen / JBL flip!) |
| Landing / Recovery | `24–31` | `lariat_brake` -> `idle` | `vic_mat_bounce` -> `down` | Attacker skids to athletic halt; defender crashes flat on back |

- **Audio & FX:** `whiff` -> `punch_3` + `impact_grunt_heavy`, heavy mat bounce (`95.0`), gold/white strike smear along arm path, dust burst on skid & mat crash.

---

## 3. Snapmare

- **Category:** Low-Damage Front Grapple / Opening Chain Takedown
- **Match Frequency:** Very High (4–8× per match)
- **Eligible Roster:** `cruiser` & `heavy` (Technical, All-Rounder, High-Flyer, Dirty Tech — Bret, Owen, HBK, Flair, Mr. Perfect, Sting, Macho)
- **Limb Wear Zone:** `head` (`+4.5` wear) | **Outcome:** Defender lands seated/supine (`down`, short recovery — sets up chinlock/kick/elbow drop!)
- **Target Timing (60 Hz):** `42 ticks` (`0.70s`) — Collar Lock `0–6`, Shoulder Pivot `7–14`, Hip Flip `15–22`, **Mat Impact `23`**, Recovery `24–41`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Headlock Grip | `00–06` | `snapmare_grab` | `grapple_lock` | Attacker secures neck over shoulder, turns hip inward |
| Forward Tug | `07–14` | `snapmare_turn` | `vic_snap_lean` | Attacker drops weight onto front knee, pulling defender over shoulder |
| Over-the-Shoulder | `15–22` | `snapmare_pull` | `vic_snap_invert` | Defender tucks legs and flips smoothly overhead (`z` peaks ~58) |
| **Mat Landing** | `23–27` | `snapmare_kneel` | `vic_snap_seat` | Defender hits mat tailbone/back first with brisk mat bounce |
| Follow-Up Stance | `28–41` | `getup_rise` -> `idle` | `down` | Attacker pops straight up facing seated/downed foe (prime for running dropkick/kick!) |

- **Audio & FX:** `grab` (`t=3`), `whiff` (`t=15`), `mat` (`t=23`), light mat bounce (`55.0`), crisp dust puff.

---

## 4. Arm Drag

- **Category:** Standing Counter / Irish-Whip Rebound Takedown / Low Grapple
- **Match Frequency:** High (3–6× per match, classic babyface shine sequence)
- **Eligible Roster:** `cruiser` & agile `heavy` (Bret, Owen, HBK, Macho, Sting, Booker T, Rock, Cena, Isabel)
- **Limb Wear Zone:** `torso` (`+3.5` wear) | **Outcome:** High-momentum tumble knockdown (`down`) + `+6` Babyface Momentum
- **Target Timing (60 Hz):** `44 ticks` (`0.73s`) — Wrist Catch `0–6`, Hip Drop & Pivot `7–15`, High Toss Arc `16–23`, **Mat Impact `24`**, Roll-Up `25–43`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Arm Catch | `00–06` | `armdrag_catch` | `run` / `grapple_lock` | Attacker catches incoming wrist/arm with both hands |
| Sidestep Pivot | `07–15` | `armdrag_drop` | `vic_armdrag_lift` | Attacker drops hip/back toward canvas, redirecting defender's momentum |
| Airborne Flip | `16–23` | `armdrag_pull` | `vic_armdrag_arc` | Defender sails horizontally overhead (`z` peaks ~66, crisp 180° arc) |
| **Mat Crash** | `24–29` | `armdrag_sit` | `vic_mat_bounce` | Defender hits flat on back far across anchor (`vic_f = +82`) |
| Crisp Pop-Up | `30–43` | `getup_rise` -> `idle` | `down` | Attacker kips/pops up cleanly; defender rolls holding shoulder |

- **Audio & FX:** `grab` (`t=4`), `whiff` (`t=16`), `slam` (`t=24`), crowd pop (`0.35`) when triggered as an Irish-Whip counter!

---

## 5. Hip Toss *(Dedicated 60 Hz v2 Upgrade)*

- **Category:** Low-Damage Grapple / Running Counter Throw (Currently legacy `throws16`)
- **Match Frequency:** High (3–6× per match, universal Golden Era staple)
- **Eligible Roster:** All `cruiser` & `heavy` legends (signature early-match throw for Hogan, Macho, Bret, Flair, Warrior, Rock)
- **Limb Wear Zone:** `torso` (`+4.0` wear) | **Outcome:** Classic back-flat slam (`down`) with brisk horizontal slide
- **Target Timing (60 Hz):** `46 ticks` (`0.77s`) — Lockup `0–5`, Hip-In Pivot `6–14`, High Vertical Flip `15–26`, **Impact `28`**, Stand Recovery `29–45`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Underhook Entry | `00–05` | `hiptoss_enter` | `grapple_lock` | Attacker slides arm under armpit and clamps opposite wrist |
| Hip-Load Pivot | `06–14` | `hiptoss_load` | `vic_hiptoss_load` | Attacker backs hip cleanly into defender's waist, knees bent |
| High Launch Arc | `15–26` | `hiptoss_hurl` | `vic_hiptoss_apex` | Defender swings upright inverted over attacker's hip (`z` peaks ~84, `vic_trail=True`) |
| **Mat Impact** | `27–31` | `hiptoss_follow` | `vic_hiptoss_impact` | Attacker stays planted in wide martial arts stance; defender crashes flat behind/across |
| Bounce & Reset | `32–45` | `idle` | `vic_mat_bounce` -> `down` | Clean 0px exit alignment (`atk_f = +24`, `vic_f = -86`) |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=13`), `slam` (`t=28`), `bounce` (`t=32`), mat bounce (`105.0`), shockwave + dust burst.
