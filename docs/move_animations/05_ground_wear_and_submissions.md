# Move Animation Pack 05 — Ground Attacks & Classic Submissions (Moves 21–25)

Downed-opponent control and mid-match submission wear drive Sprint 2's **3-Zone Limb Wear** (`head` / `torso` / `legs`) and set up finishing sequences. These **5 moves** give grounded combat authentic 80s/90s psychology beyond generic stomps.

---

## 21. Standing / Running Leg Drop

- **Category:** Ground Drop Attack (`Y` / `Dir+Y` on downed foe — standard non-finisher version distinct from Hogan's Atomic Leg Drop!)
- **Match Frequency:** High (2–5× per match)
- **Eligible Roster:** All `cruiser` & `heavy` legends (classic ground staple for Bret, HBK, Macho, Sting, Rock, Booker T, DDP)
- **Limb Wear Zone:** `head` (`+5.5` wear) | **Outcome:** Extends grounded stay (`down_duration`) with brisk neck-jolt bounce
- **Target Timing (60 Hz):** `44 ticks` (`0.73s`) — Leap & Leg Swing `0–15`, Peak Hang `16–20`, **Impact `22`**, Sit-Up Recovery `23–43`

### Keyframe Breakdown (5 Attacker + 3 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Hop & Leg Whip | `00–15` | `legdrop_jump` | `down` | Attacker leaps (`z=46`) swinging lead leg horizontally across defender's throat |
| Horizontal Drop | `16–21` | `legdrop_apex` | `down` | Classic seated-in-midair silhouette, far knee tucked |
| **Impact Crash** | `22–26` | `legdrop_land` | `vic_mat_bounce` | Hamstring/calf crashes across throat; defender hops slightly off mat |
| Stand Up | `27–43` | `getup_push` -> `idle` | `down` | Clean transition back to standing |

- **Audio & FX:** `whiff` (`t=10`), `slam` (`t=22`), light mat bounce (`72.0`), dust puff.

---

## 22. Bionic Elbow / Theatrical Fist Drop

- **Category:** Ground Strike / Showman Ground Drop (`B` / `Y` on downed opponent)
- **Match Frequency:** Medium-High (2–4× per match for showmen, brawlers & classic faces)
- **Eligible Roster:** All 25 legends (classic Dusty / Hogan / Macho / Rock / Cena / Piper theatrical ground drop!)
- **Limb Wear Zone:** `head` (`+5.0` wear) | **Outcome:** Bonus `+5` Momentum & crowd cheer on windup!
- **Target Timing (60 Hz):** `46 ticks` (`0.77s`) — Windup Point/Dance `0–14`, Leap Drop `15–24`, **Fist Impact `25`**, Pop-Up `26–45`

### Keyframe Breakdown (5 Attacker + 2 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Theatrical Windup | `00–14` | `fdrop_windup` | `down` | Attacker raises fist high overhead, drawing crowd pop before dropping |
| Hop & Drive | `15–24` | `fdrop_leap` | `down` | Crisp low leap (`z=34`), driving fist straight downward toward forehead |
| **Mat Crash** | `25–29` | `fdrop_impact` | `vic_mat_bounce` | Fist drives into brow; attacker catches weight on opposite palm/knee |
| Rise | `30–45` | `getup_rise` -> `idle` | `down` | Smooth stand-up |

- **Audio & FX:** `whiff` (`t=15`), `punch_3` + `mat` (`t=25`), hit spark on brow, mini crowd pop (`0.35`).

---

## 23. Boston Crab / Single-Leg Crab

- **Category:** Mid-Match Ground Submission Hold (Leg-Wear Specialist Move)
- **Match Frequency:** Medium-High (1–3× per match — premier leg-damage submission!)
- **Eligible Roster:** All `technical`, `allrounder`, `dirty_tech` & `heavy` legends (Bret, Owen, Flair, Mr. Perfect, Sting, Jericho/classic style)
- **Limb Wear Zone:** `legs` (`+12.0` wear over hold!) + `torso` | **Outcome:** Live Timed Submission Mini-Game (`submission` interaction — drains leg wear to trigger Sprint 2 Limp!)
- **Target Timing (60 Hz):** Lock-In `28 ticks` (`0.47s`) -> Repeating 4-Cel Wrench Loop (`7f/cel`) -> Release/Break `18 ticks`

### Keyframe Breakdown (6 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Ankle Hook & Turn | `00–14` | `crab_grab` | `vic_crab_turn` | Attacker grabs both ankles and flips supine defender belly-down |
| Step-Over Seat | `15–27` | `crab_stepover` | `vic_crab_prone` | Attacker steps cleanly over calves and sits back against lower spine |
| **Wrench Loop (4 Cels)** | Loop | `crab_sit_1`, `crab_sit_2` | `vic_crab_arch_1`, `vic_crab_arch_2`, `vic_crab_crawl` | Interlocked deep sit-back torque; defender claws canvas trying to crawl to ropes! |
| Kick-Off / Escape | Break | `hit_stagger` | `getup_push` | Defender bucks legs forward or reaches bottom rope (`rope_break`) |

- **Audio & FX:** `grab` (`t=4`), rhythmic `impact_grunt` during wrench beats, `ref` moves to `sub_check` pose directly in front of defender's face!

---

## 24. Camel Clutch

- **Category:** Ground Powerhouse / Heel Submission Hold (Prone Back & Neck Wrench!)
- **Match Frequency:** Medium (1–2× per match for heels & super-heavies)
- **Eligible Roster:** `heel` & `powerhouse` / `super_heavy` (Iron Sheik / Yokozuna / Earthquake / Rick Rude / DiBiase / Sid / Flair)
- **Limb Wear Zone:** `torso` (`+10.0`) & `head` (`+8.0`) | **Outcome:** Live Submission Mini-Game on prone opponent (synergizes directly with F5 / Bulldog prone landings!)
- **Target Timing (60 Hz):** Lock-In `30 ticks` (`0.50s`) -> Repeating 4-Cel Chin-Pull Loop (`8f/cel`) -> Break `18 ticks`

### Keyframe Breakdown (6 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Mount Lower Back | `00–14` | `clutch_mount` | `cg_vic_f5_prone` | Attacker sits squarely on prone opponent's lower back, hooks arms over thighs |
| Chin Clasp | `15–29` | `clutch_lock` | `vic_clutch_lift` | Attacker locks hands under chin and yanks torso upward |
| **Wrench Loop (4 Cels)** | Loop | `clutch_pull_1`, `clutch_pull_2` | `vic_clutch_strain_1`, `vic_clutch_strain_2` | Dramatic backward chin-wrench arch; defender grimaces & flails palms |
| Escape Roll | Break | `fall` / `hit_stagger` | `getup_knee` | Defender surges forward to dump attacker off back |

- **Audio & FX:** `grab` (`t=6`), `crowd_boo` on lock-in, rhythmic grunt cues, `ref` in `sub_check`.

---

## 25. Abdominal Stretch *(With Heel Rope-Grab Variant!)*

- **Category:** Standing Technical / Dirty Heel Submission Hold
- **Match Frequency:** Medium (1–3× per match — quintessential 1980s/1990s WWF heat spot!)
- **Eligible Roster:** All `technical` & `dirty_tech` legends (Ric Flair, Roddy Piper, Ted DiBiase, Jake Roberts, Rick Rude, Bret, Mr. Perfect)
- **Limb Wear Zone:** `torso` (`+11.0` wear) | **Outcome:** Standing Submission Hold; **Dirty Heel Bonus** when near ropes: attacker sneaks free hand onto top rope for `+35%` pressure until caught by Ref!
- **Target Timing (60 Hz):** Lock-In `26 ticks` (`0.43s`) -> Standing Wrench Loop (`9f/cel`) -> Hip-Toss Reversal or Escape

### Keyframe Breakdown (6 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Leg & Arm Grapevine | `00–13` | `ab_enter` | `vic_ab_caught` | Attacker steps behind near leg, grapevining calf and hooking far arm over shoulder |
| Side Torque Lock | `14–25` | `ab_lock` | `vic_ab_stretch` | Attacker pulls sideways stretching defender's ribcage taut |
| **Wrench + Rope Cheat** | Loop | `ab_wrench`, `ab_rope_cheat` | `vic_ab_strain_1`, `vic_ab_strain_2` | Alternate cel shows heel slyly grabbing the top rope whenever Referee's back is turned! |
| Hip-Toss Counter | Break | `fall` | `hiptoss_hurl` | Classic wrestling escape: defender pops hips to flip heel over! |

- **Audio & FX:** `grab` (`t=5`), `crowd_boo` when rope-cheat cel triggers, `ref_whistle` if Referee turns and catches the rope grab!
