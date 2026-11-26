# Move Animation Pack 08 — Flagship Finishers & PPV Spectacles (Moves 36–40)

The closing 60 seconds of a WrestleMania main event live and die on **unmistakable finisher silhouettes** that look incredible in slow-motion Instant Replay. These **5 showcase animations** elevate our biggest finishers and powerhouse icons to full 60 Hz synchronized v2 quality.

---

## 36. Chokeslam

- **Category:** Super-Heavy / Powerhouse Critical Grapple & Signature Finisher (Nash / Sid / Yokozuna / Giant / Monster archetype!)
- **Match Frequency:** High for giants & super-heavies (1–2× per match — essential wrestling spectacle!)
- **Eligible Roster:** `super_heavy` & tall `heavy` powerhouses (Kevin Nash, Sycho Sid, Yokozuna, Earthquake, Scott Hall, Lex Luger)
- **Limb Wear Zone:** `torso` (`+11.0`) & `head` (`+6.0`) | **Outcome:** Highest elevation straight-down crash in the game (`z` peaks `~112`), `finisher_stun_timer = 7.0s`!
- **Target Timing (60 Hz):** `76 ticks` (`1.27s`) — Throat Goozle `0–14`, Dramatic Pause `15–22`, One-Hand Sky Hoist `23–42`, **Thunderous Drive `46`**, Towering Stand `47–75`

### Keyframe Breakdown (8 Attacker + 8 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Throat Goozle | `00–14` | `cslam_grab` | `vic_cslam_choked` | Giant clamps one massive hand around throat, other hand grabs trunks/back |
| Crowd Pause | `15–22` | `cslam_glare` | `vic_cslam_kick` | 8-tick dramatic freeze — crowd gasps & camera begins slight zoom! |
| Sky-High Lift | `23–40` | `cslam_lift_mid` -> `cslam_apex` | `vic_cslam_air_1` -> `vic_cslam_apex` | Defender hoisted nearly vertical at max height (`z=112`), legs kicking mid-air |
| **Violent Slam** | `41–48` | `cslam_drive` -> `cslam_impact` | `vic_cslam_desc` -> `vic_cslam_impact` | Attacker bends knee driving defender straight down (`vic_trail=True`, huge mat crater bounce `148.0`) |
| Towering Stand | `49–75` | `cslam_stand` -> `idle` | `vic_mat_bounce` -> `down` | Giant towers over sprawled foe with arms spread |

- **Audio & FX:** `grab` (`t=6`), `crowd_ooh` (`t=24`), `lift` (`t=28`), `slam_finisher` (`t=46`), `bounce` (`t=50`), Instant Replay trigger!

---

## 37. Tombstone Piledriver

- **Category:** Iconic Inverted Kneeling Piledriver (Critical / Finisher Showcase — visually distinct from seated `PILEDRIVER`!)
- **Match Frequency:** Showcase Special (1× per match — iconic Phenom / big-match PPV finisher)
- **Eligible Roster:** Tall `heavy` & `super_heavy` (Sycho Sid, Sting, Kevin Nash, Create-a-Legend Powerhouse/Phenom presets!)
- **Limb Wear Zone:** `head` (`+14.0` wear!) | **Outcome:** Massive head-spike knockdown (`finisher_stun_timer = 8.5s`), optional theatrical cross-arm pin transition!
- **Target Timing (60 Hz):** `84 ticks` (`1.40s`) — Scoop & Invert `0–22`, Shoulder-High Vertical Hold `23–38`, **Kneeling Drop Impact `46`**, Roll-Off / Pin Pose `47–83`

### Keyframe Breakdown (8 Attacker + 7 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Scoop & Flip | `00–22` | `tomb_scoop` -> `tomb_invert` | `vic_tomb_flip_1`, `vic_tomb_flip_2` | Attacker scoops defender up over shoulder and flips them straight upside-down belly-to-belly |
| Vertical Hold | `23–38` | `tomb_hold_tall` | `vic_tomb_inverted` | Defender held rigidly vertical upside-down, head safely framed near attacker's thighs (`z=48`) |
| **Kneeling Spike** | `39–48` | `tomb_jump` -> `tomb_kneel_impact` | `vic_tomb_drop` -> `vic_tomb_spike` | Small hop straight onto BOTH knees simultaneously (`t=46`), driving crown into canvas! |
| Release & Stand | `49–83` | `tomb_release` -> `idle` | `vic_tomb_collapse` -> `down` | Defender flops flat onto back; attacker rises cleanly (or chains straight into `X` pin!) |

- **Audio & FX:** `grab` (`t=6`), `lift` (`t=18`), `crowd_ooh` (`t=28`), `slam_finisher` (`t=46`), mat bounce (`145.0`), Instant Replay trigger!

---

## 38. Stone Cold Stunner *(Dedicated 60 Hz Synchronized v2 Upgrade)*

- **Category:** Flagship Signature Finisher (`STONE COLD STUNNER` — upgrades legacy `finisher16` into frame-perfect synced choreography!)
- **Match Frequency:** Every Stone Cold match (and Create-a-Legend Brawler favorite!)
- **Eligible Roster:** Stone Cold Steve Austin (+ CAL unlockable finisher)
- **Limb Wear Zone:** `head` (`+13.0` wear) | **Outcome:** Explosive jawbreaker recoil — defender launches high & backward like The Rock/Scott Hall classic sell!
- **Target Timing (60 Hz):** `64 ticks` (`1.07s`) — Gut Kick `0–12`, Three-Quarter Facelock `13–24`, **Seated Jaw Drop `34`**, Explosive Rock-Style Ricochet Sell `35–63`

### Keyframe Breakdown (7 Attacker + 8 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Mid-Section Boot | `00–12` | `stun_kick` | `vic_gut_fold` | Snappy gut kick doubles defender completely over (`t=8` light hit spark + `kick` SFX!) |
| Spin & Facelock | `13–24` | `stun_pivot_lock` | `vic_stun_hooked` | Austin spins 180° hooking chin cleanly over right shoulder |
| **Seated Jawbreaker** | `25–36` | `stun_drop` -> `stun_sit_impact` | `vic_stun_snap` | Austin drops straight onto tailbone (`t=34`); defender's jaw explodes off shoulder! |
| Iconic Oversell Flip | `37–50` | `stun_sit_recoil` | `vic_stun_launch`, `vic_stun_flip` | Defender springs straight upward (`z=52`) and flips backward onto back (`vic_trail=True`)! |
| Fired-Up Stand | `51–63` | `getup_push` -> `idle` | `vic_mat_bounce` -> `down` | Austin pops up talking trash; crowd goes ballistic! |

- **Audio & FX:** `kick` (`t=8`), `grab` (`t=18`), `slam_finisher` (`t=34`), `crowd_pop` (`1.0`), `bounce` (`t=46`), Instant Replay trigger!

---

## 39. Sweet Chin Music / Superkick *(Dedicated 60 Hz Synchronized v2 Upgrade)*

- **Category:** Flagship Signature Finisher (`SWEET CHIN MUSIC` — upgrades legacy `finisher16`!)
- **Match Frequency:** Every Shawn Michaels match (and High-Flyer / Striker CAL favorite!)
- **Eligible Roster:** Shawn Michaels (+ CAL unlockable finisher)
- **Limb Wear Zone:** `head` (`+13.5` wear) | **Outcome:** Lightning-fast chin blast launching defender limp across the ring (`finisher_stun_timer = 8.0s`)
- **Target Timing (60 Hz):** `58 ticks` (`0.97s`) — Band-Tuning Stomps `0–18`, Step-Pivot Spin `19–26`, **Chin-Blast Superkick `28`**, Ragdoll Collapse `29–57`

### Keyframe Breakdown (7 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| "Tuning Up the Band" | `00–18` | `scm_stomp_1`, `scm_stomp_2` | `dizzy_sway_l` | 2 unmistakable rhythmic mat stomps (`t=4`, `t=12`) drawing rhythmic crowd claps! |
| Step-In Pivot | `19–26` | `scm_step_turn` | `vic_scm_turn` | Defender turns groggily straight into HBK's sidestep windup |
| **Superkick Blast** | `27–33` | `scm_kick_extend` | `vic_scm_chin_snap` | Crisp leg-slap full extension flush to chin (`t=28`); white crescent smear + jaw sweat burst! |
| Ragdoll Timber Fall | `34–46` | `scm_follow` | `vic_scm_limp_air` | Defender goes completely limp collapsing backward (`vic_trail=True`, `vic_f = +96`) |
| Recovery | `47–57` | `idle` | `vic_mat_bounce` -> `down` | HBK drops smoothly into ready stance (or collapses dramatically if exhausted!) |

- **Audio & FX:** `stomp_mat` (`t=4`, `t=12`), `whiff` (`t=24`), `superkick` (`t=28`), `crowd_pop` (`1.0`), `mat` (`t=44`), Instant Replay trigger!

---

## 40. Diamond Cutter / RKO *"Outta Nowhere"* *(Dedicated 60 Hz Synchronized v2 Upgrade)*

- **Category:** Flagship Signature Finisher (`DIAMOND CUTTER` — upgrades legacy `finisher16`, ultra-fast snappy counter finisher!)
- **Match Frequency:** Every DDP match (and All-Rounder / Tweener favorite!)
- **Eligible Roster:** Diamond Dallas Page (+ CAL unlockable finisher)
- **Limb Wear Zone:** `head` (`+13.0` wear) | **Outcome:** Explosive sudden leap-grab & flat face-first mat crash (`down_prone = True`, `finisher_stun_timer = 8.0s`)
- **Target Timing (60 Hz):** `54 ticks` (`0.90s`) — Sudden Leap-In `0–11`, Mid-Air 3/4 Neck Catch `12–21`, Horizontal Fall `22–31`, **Face-First Crash `32`**, Kip-Up / Pop `33–53`

### Keyframe Breakdown (7 Attacker + 7 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Sudden Spring | `00–11` | `cut_leap` | `idle` / `hit_stagger` | Attacker explodes off feet horizontally (`z=42`) reaching for defender's head! |
| Mid-Air Neck Catch | `12–21` | `cut_catch_air` | `vic_cut_yanked` | Both airborne horizontally — attacker's arm locks squarely over defender's neck (`vic_trail=True`) |
| Flat Horizontal Drop | `22–31` | `cut_descend` | `vic_cut_descend` | Parallel horizontal plummet straight toward canvas |
| **Faceplant Crash** | `32–37` | `cut_impact_back` | `vic_cut_faceplant` | Attacker lands flat on back; defender's face/jaw craters into mat (`mat_bounce = 142.0`) |
| Bounce & Prone Sell | `38–53` | `getup_push` -> `idle` | `cg_vic_f5_impact` -> `cg_vic_f5_prone` | Defender pops up off face and settles face-down prone! |

- **Audio & FX:** `dive_whoosh` (`t=4`), `grab` (`t=13`), `slam_finisher` (`t=32`), `crowd_pop` (`1.0`), `bounce` (`t=38`), Instant Replay trigger!
