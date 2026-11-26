# Move Animation Pack 03 — Core Mid-Match Grapples & Power Slams (Moves 11–15)

Once the opening shine transitions into the meat of the match, these **5 signature mid-match slams and throws** establish weight, strength, and ring dominance across powerhouses, technicians, and classic legends.

---

## 11. Scoop Powerslam (Standing & Running Counter)

- **Category:** Medium/High Front Grapple & Irish-Whip Running Counter (`X` counter on running foe!)
- **Match Frequency:** High (2–5× per match)
- **Eligible Roster:** `heavy` & `super_heavy` (Ultimate Warrior, British/Powerhouse style, Sting, Lex Luger, Cena, Rock, Sid, Nash)
- **Limb Wear Zone:** `torso` (`+8.0` wear) | **Outcome:** Explosive rolling mat impact (`down`), attacker rolls onto knees cleanly
- **Target Timing (60 Hz):** `58 ticks` (`0.97s`) — Scoop Catch `0–10`, Shoulder Lock & Stride `11–22`, Mid-Air Dive Twist `23–33`, **Slam Impact `34`**, Roll-Off `35–57`

### Keyframe Breakdown (7 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Mid-Section Scoop | `00–10` | `pslam_catch` | `vic_pslam_caught` | Attacker scoops defender across right shoulder at chest height |
| Forward Charge | `11–22` | `pslam_carry` | `vic_pslam_horiz` | 1–2 heavy forward steps building speed (`atk_f` shifts `+24`) |
| Diving Rotation | `23–33` | `pslam_leap` | `vic_pslam_twist` | Attacker leaves feet horizontally (`z=28`), slamming defender flat beneath them |
| **Impact Crash** | `34–38` | `pslam_impact` | `vic_pslam_impact` | Full body weight lands squarely across defender's ribs |
| Roll-Off Stand | `39–57` | `getup_knee` -> `idle` | `vic_mat_bounce` -> `down` | Attacker rolls cleanly forward off torso to standing |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=10`), `slam_heavy` (`t=34`), `call_power_slam`, heavy mat bounce (`132.0`), crowd pop (`0.65`).

---

## 12. Sidewalk Slam

- **Category:** Medium/High Front Grapple (Powerhouse Signature Kit `A`/`B`)
- **Match Frequency:** High for big men (2–4× per match)
- **Eligible Roster:** `super_heavy` & `heavy` powerhouses (Kevin Nash, Sycho Sid, Yokozuna, Earthquake, Scott Hall, Lex Luger)
- **Limb Wear Zone:** `torso` (`+7.5` wear) | **Outcome:** Flat side-drop knockdown (`down`), attacker drops to one knee & rises fast
- **Target Timing (60 Hz):** `56 ticks` (`0.93s`) — Side Waist Scoop `0–11`, Elevated Side Hold `12–23`, Side-Fall Drive `24–33`, **Impact `34`**, Recovery `35–55`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Side-Lock Scoop | `00–11` | `swslam_scoop` | `vic_swslam_bend` | Attacker steps side-by-side, wrapping inside arm across defender's chest/waist |
| High Side Lift | `12–23` | `swslam_hold` | `vic_swslam_air` | Defender hoisted sideways at waist/rib height (`z=42`), legs dangling |
| Sideways Drop | `24–33` | `swslam_drop` | `vic_swslam_desc` | Attacker drops backward/sideways onto outer hip, driving foe flat beside them |
| **Canvas Slam** | `34–38` | `swslam_impact` | `vic_swslam_impact` | Crisp simultaneous mat thud (`atk_in_front=True`) |
| Stand Up | `39–55` | `getup_push` -> `idle` | `down` | Attacker climbs straight up ready to cover or taunt |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=12`), `slam_heavy` (`t=34`), `bounce` (`t=38`), mat bounce (`124.0`).

---

## 13. Samoan Drop

- **Category:** Medium/High Front Grapple (Powerhouse & Brawler Staple)
- **Match Frequency:** Medium-High (2–3× per match)
- **Eligible Roster:** `super_heavy` & `heavy` (Yokozuna, The Rock, Earthquake, Warrior, Cena)
- **Limb Wear Zone:** `torso` (`+8.5` wear) | **Outcome:** Heavy back-crash (`down`), attacker rolls back cleanly to feet
- **Target Timing (60 Hz):** `64 ticks` (`1.07s`) — Fireman's Hoist `0–16`, Shoulder Carry Beat `17–25`, Backward Throw-Back `26–37`, **Crash Impact `38`**, Recovery `39–63`

### Keyframe Breakdown (7 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Fireman's Load | `00–16` | `samoan_load` -> `samoan_carry` | `vic_samoan_carry` | Defender draped horizontally across both shoulders (`z=76`) |
| Dramatic Pause | `17–25` | `samoan_set` | `vic_samoan_carry` | 8-tick strength showcase beat before falling back |
| Fall-Back Arc | `26–37` | `samoan_fall_1`, `samoan_fall_2` | `vic_samoan_flip` | Attacker throws self straight backward, crushing defender underneath |
| **Impact Crash** | `38–42` | `samoan_impact` | `vic_samoan_impact` | Huge mat recoil (`138.0`), defender lands inverted across upper back |
| Recovery | `43–63` | `getup_knee` -> `idle` | `vic_mat_bounce` -> `down` | Attacker rolls aside to feet; defender remains splayed on back |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=14`), `whiff` (`t=27`), `slam_heavy` (`t=38`), `bounce` (`t=42`).

---

## 14. Snap Suplex

- **Category:** Low/Medium Technical Front Grapple (Fast Alternative to Stall Vertical Suplex)
- **Match Frequency:** High (3–5× per match for technicians & all-rounders)
- **Eligible Roster:** `cruiser` & `heavy` (Bret Hart, Owen Hart, Mr. Perfect, Ric Flair, HBK, Sting, DDP, Booker T)
- **Limb Wear Zone:** `torso` (`+5.5` wear) | **Outcome:** Fast whip-like back impact (`down`), minimal lift stall — hard to reverse!
- **Target Timing (60 Hz):** `48 ticks` (`0.80s`) — Facelock `0–6`, Explosive Snap Arc `7–20`, **Impact `22`**, Quick Roll-Up `23–47`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Tight Facelock | `00–06` | `snapsup_lock` | `vic_facelocked` | Low athletic crouch, arm tightly hooking neck & trunks |
| Whip-Arc Over | `07–20` | `snapsup_whip_1`, `snapsup_whip_2` | `vic_snapsup_arc_1`, `vic_snapsup_arc_2` | Zero vertical stall — legs whip through 180° in 14 ticks (`vic_trail=True`) |
| **Snap Impact** | `21–25` | `snapsup_impact` | `vic_snapsup_impact` | Crisp simultaneous mat slap (`atk_f = +10`, `vic_f = -94`) |
| Fast Recovery | `26–47` | `getup_push` -> `idle` | `vic_mat_bounce` -> `down` | Technician pops back to feet 15 ticks faster than defender! |

- **Audio & FX:** `grab` (`t=3`), `whiff` (`t=10`), `slam` (`t=22`), `call_suplex`, mat bounce (`108.0`).

---

## 15. Atomic Drop / Inverted Atomic Drop *(Dedicated 60 Hz v2 Upgrade)*

- **Category:** Medium Front/Rear Grapple (Currently legacy `throws16`, signature stunner leading into dizzy state!)
- **Match Frequency:** High (2–4× per match — iconic Golden Era WWF move)
- **Eligible Roster:** All 25 legends (especially Bret Hart, Ric Flair, Roddy Piper, Ted DiBiase, Rick Rude, Hogan, Macho)
- **Limb Wear Zone:** `legs` (`+6.5` wear) | **Outcome:** Non-knockdown **DIZZY** (`dizzy` state + gold stars — primes opponent for clothesline or finisher!)
- **Target Timing (60 Hz):** `54 ticks` (`0.90s`) — Waist Hoist `0–16`, Knee-Drive Drop `17–28`, **Knee Spike Impact `30`**, Tailbone Hop Sell `31–53`

### Keyframe Breakdown (6 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| High Waist Scoop | `00–16` | `atomic_scoop` -> `atomic_hoist` | `vic_atomic_lift` | Attacker hoists defender upright vertically (`z` peaks ~54) |
| Knee Cock & Drop | `17–29` | `atomic_knee_set` | `vic_atomic_drop` | Attacker drops rear knee, cocking front knee upward at 90° |
| **Knee-Spike Impact** | `30–34` | `atomic_knee_spike` | `vic_atomic_impact` | Defender's tailbone crashes squarely onto raised knee (`z=24`) |
| Comedic Hop-Off | `35–46` | `atomic_release` -> `idle` | `vic_tailbone_hop` | Defender hops forward clutching rear/groin, eyes wide |
| Dizzy Sway | `47–53` | `idle` | `dizzy_sway_l` (`dizzy`) | Seamless transition directly into spinning gold daze stars! |

- **Audio & FX:** `grab` (`t=4`), `lift` (`t=12`), `kick` + `impact_grunt` (`t=30`), `dizzy` (`t=44`), crowd chuckle/pop (`0.45`).
