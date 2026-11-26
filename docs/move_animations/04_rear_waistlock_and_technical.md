# Move Animation Pack 04 — Rear Waistlock & Technical Suplexes (Moves 16–20)

Sprint 2 and RC2 expanded our **Rear Waistlock Grapple** (`grapple_stance == "rear"`) and **Technical Master** archetype. These **5 synchronized rear & technical throws** make taking an opponent's back feel tactically lethal and visually distinct from front grapples.

---

## 16. German Suplex (Release & Bridging Variants)

- **Category:** Rear Waistlock High Grapple (`A` / `X` from behind — cornerstones technical wrestling!)
- **Match Frequency:** High (2–4× per match for technicians & powerhouses)
- **Eligible Roster:** All `cruiser` & `heavy` (Bridging variant for Bret, Owen, Mr. Perfect; high-arc Release variant for Warrior, Luger, Sid, Brock/powerhouses)
- **Limb Wear Zone:** `head` (`+8.0` wear) | **Outcome:** High-back/neck crash (`down`, bridging variant holds dramatic 10-tick arch!)
- **Target Timing (60 Hz):** `62 ticks` (`1.03s`) — Rear Waistlock `0–8`, Explosive Back-Arch `9–24`, **Impact `28`**, Bridge Hold `29–40`, Recovery `41–61`

### Keyframe Breakdown (7 Attacker + 7 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Rear Clasp | `00–08` | `germ_waistlock` | `vic_germ_trapped` | Attacker locked tightly behind defender's waist, knees loaded |
| Explosive Launch | `09–18` | `germ_arch_1` | `vic_germ_air_1` | Attacker explodes upward/backward; defender's legs kick skyward (`z=62`) |
| Inverted Apex | `19–27` | `germ_arch_2` | `vic_germ_inv` | Defender completely inverted overhead (`vic_trail=True`) |
| **Neck/Shoulder Impact** | `28–32` | `germ_bridge` | `vic_germ_spike` | Defender lands high on upper shoulders/neck; attacker arches on tiptoes |
| Bridge Hold / Release | `33–42` | `germ_bridge` (or `germ_release`) | `vic_mat_bounce` | Technicians hold gorgeous Olympic bridge; powerhouses launch foe tumbling! |
| Roll Recovery | `43–61` | `getup_knee` -> `idle` | `down` | Clean separation (`atk_f = +18`, `vic_f = -92`) |

- **Audio & FX:** `grab` (`t=3`), `lift` (`t=10`), `slam_heavy` (`t=28`), `call_suplex`, mat bounce (`130.0`), crowd `"OOH!"` pop (`0.75`).

---

## 17. Belly-to-Belly Suplex (Overhead & Side)

- **Category:** Medium/High Front Grapple & Running Catch Counter
- **Match Frequency:** Medium-High (2–3× per match)
- **Eligible Roster:** Powerhouses, Technicians & Super-Heavies (Yokozuna, Earthquake, Luger, Owen, Bret, Mr. Perfect, Warrior, Cena)
- **Limb Wear Zone:** `torso` (`+7.0` wear) | **Outcome:** Overhead release flip (`down` with long horizontal slide across ring!)
- **Target Timing (60 Hz):** `56 ticks` (`0.93s`) — Bearhug Clasp `0–10`, Hip Pop & Arch `11–23`, Overhead Toss `24–31`, **Crash Impact `32`**, Recovery `33–55`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Chest-to-Chest Clasp | `00–10` | `b2b_clasp` | `vic_b2b_hugged` | Tight bearhug lock chest-to-chest, hips low |
| Explosive Arch | `11–23` | `b2b_arch` | `vic_b2b_launch` | Attacker throws hips forward and arches overhead (`z=74`) |
| Release Flight | `24–31` | `b2b_release` | `vic_b2b_flip` | Defender sails clean overhead behind attacker (`vic_trail=True`) |
| **Mat Crash** | `32–36` | `b2b_land` | `vic_b2b_impact` | Heavy flat landing far behind attacker (`vic_f = -98`) |
| Recovery | `37–55` | `getup_push` -> `idle` | `vic_mat_bounce` -> `down` | Attacker rolls to knees and stands tall |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=12`), `slam_heavy` (`t=32`), `bounce` (`t=36`), mat bounce (`125.0`).

---

## 18. Back Suplex / Backdrop Driver *(Dedicated 60 Hz v2 Upgrade)*

- **Category:** Primary Rear Waistlock Grapple (`A` from behind — replaces legacy single-pose `BACK DROP`)
- **Match Frequency:** High (3–5× per match)
- **Eligible Roster:** All 25 legends (universal Rear Grapple `A` baseline)
- **Limb Wear Zone:** `torso` (`+6.0` wear) | **Outcome:** Crisp standing over-the-shoulder flip (`down`)
- **Target Timing (60 Hz):** `52 ticks` (`0.87s`) — Waistlock Dip `0–9`, High Side Hoist `10–21`, Over-Shoulder Dump `22–31`, **Impact `32`**, Recovery `33–51`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Rear Waist Dip | `00–09` | `bdrop_duck` | `vic_bdrop_lock` | Attacker ducks shoulder cleanly underneath defender's rear hip |
| Elevated Lift | `10–21` | `bdrop_hoist` | `vic_bdrop_high` | Defender lifted high on shoulder (`z=68`), body angling sideways |
| Over-the-Back Drop | `22–31` | `bdrop_fall` | `vic_bdrop_desc` | Attacker falls backward/sideways driving defender's upper back down |
| **Impact** | `32–36` | `bdrop_impact` | `vic_bdrop_impact` | Sharp mat crash (`atk_f = +24`, `vic_f = -82`) |
| Stand Up | `37–51` | `getup_knee` -> `idle` | `vic_mat_bounce` -> `down` | Smooth transition back to neutral |

- **Audio & FX:** `grab` (`t=3`), `lift` (`t=11`), `slam` (`t=32`), `bounce` (`t=36`).

---

## 19. Russian Leg Sweep

- **Category:** Medium Front/Side Technical Grapple (Bret Hart's signature "Five Moves of Doom"!)
- **Match Frequency:** Medium-High (2–3× per match for technicians & crafty heels)
- **Eligible Roster:** `technical`, `dirty_tech`, `allrounder` (Bret, Owen, Mr. Perfect, Flair, Sting, Jake Roberts, Rick Rude)
- **Limb Wear Zone:** `head` (`+5.5` wear) + `legs` (`+3.0` wear) | **Outcome:** Fast flat back-of-head snap (`down`), low vertical arc, fast recovery!
- **Target Timing (60 Hz):** `48 ticks` (`0.80s`) — Side Headlock & Leg Hook `0–11`, Backward Fall Sweep `12–23`, **Simultaneous Crash `24`**, Roll-Up `25–47`

### Keyframe Breakdown (6 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Side Hook & Leg Trip | `00–11` | `rls_hook` | `vic_rls_hooked` | Standing shoulder-to-shoulder; attacker's arm hooks neck, near leg hooks behind knee |
| Kick-Out Sweep | `12–23` | `rls_sweep` | `vic_rls_fall` | Attacker kicks hooked leg cleanly forward while falling straight backward |
| **Flat Mat Crash** | `24–28` | `rls_land` | `vic_rls_impact` | Both hit canvas side-by-side in unison; defender's head snaps against mat |
| Technical Roll-Up | `29–47` | `getup_push` -> `idle` | `vic_mat_bounce` -> `down` | Attacker pops up right beside defender's legs (sets up Sharpshooter!) |

- **Audio & FX:** `grab` (`t=4`), `whiff` (`t=13`), `slam` (`t=24`), mat bounce (`102.0`).

---

## 20. Full Nelson Slam

- **Category:** Heavy Rear Grapple (Powerhouse Signature Rear `X`)
- **Match Frequency:** Medium (1–3× per match for powerhouses & super-heavies)
- **Eligible Roster:** `powerhouse` & `super_heavy` (Lex Luger, Sycho Sid, Ultimate Warrior, Kevin Nash, Earthquake, Yokozuna)
- **Limb Wear Zone:** `torso` (`+7.5` wear) | **Outcome:** Violent standing throw-down (`down`), attacker stays upright flexing!
- **Target Timing (60 Hz):** `60 ticks` (`1.00s`) — Full Nelson Lock `0–14`, Vertical Shake & Lift `15–28`, Forward Whip Slam `29–37`, **Impact `38`**, Power Stance `39–59`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Full Nelson Clamp | `00–14` | `fn_lock` | `vic_fn_trapped` | Attacker threads both arms under armpits, locking fingers behind defender's neck |
| Power Hoist | `15–28` | `fn_lift` | `vic_fn_dangling` | Defender lifted completely off feet (`z=36`), kicking helplessly |
| Rotational Slam | `29–37` | `fn_whip` | `vic_fn_desc` | Attacker swings torso forward and hurls defender back-first into mat |
| **Impact Crash** | `38–42` | `fn_release` | `vic_fn_impact` | Attacker stands tall as defender bounces off canvas (`vic_f = +76`) |
| Reset | `43–59` | `idle` | `vic_mat_bounce` -> `down` | Dominant standing recovery |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=16`), `slam_heavy` (`t=38`), `bounce` (`t=42`), mat bounce (`128.0`).
