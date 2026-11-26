# Move Animation Pack 02 — Common Running, Rebound & Counter Attacks (Moves 6–10)

Every Irish Whip creates a split-second clash in the center of the ring. These **5 everyday running & rebound moves** give brawlers, giants, and high-flyers unmistakable silhouettes when colliding off the ropes.

---

## 6. Standing / Running Big Boot

- **Category:** Running / Standing Heavy Kick (`B` while running or powerhouse standing heavy kick)
- **Match Frequency:** Very High (4–8× per match for giants & brawlers)
- **Eligible Roster:** `heavy` & `super_heavy` (Hogan's comeback staple, Kevin Nash, Sycho Sid, Scott Hall, Undertaker/brawler archetypes)
- **Limb Wear Zone:** `head` (`+7.0` wear) | **Outcome:** Instant knockdown (`fall` -> `down`) with dramatic backward snap
- **Target Timing (60 Hz):** `28 ticks` (`0.47s`) — Chamber `0–6`, Full-Extension Sole Thrust `7–14`, Hold `15–18`, Recovery `19–27`

### Keyframe Breakdown (5 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Knee Chamber | `00–06` | `bigboot_chamber` | `run` / `idle` | Planted rear boot locks; lead knee raises sharply to waist |
| **Sole Extension** | `07–14` | `bigboot_extend` | `vic_boot_jaw` | Full horizontal leg extension, boot sole flat at chin height (`reach = 108px`) |
| Knockback Snap | `15–18` | `bigboot_hold` | `vic_boot_flyback` | Defender's head whips backward, arms fly out wide |
| Plant & Reset | `19–27` | `bigboot_land` -> `idle` | `fall` -> `down` | Heavyweight stamps boot back down authoritatively |

- **Audio & FX:** `whiff` (`t=6`), `kick` + `impact_grunt_heavy` (`t=9`), heavy hit spark at jaw height, white impact arc smear.

---

## 7. Flying Dropkick *(Dedicated 60 Hz v2 Upgrade)*

- **Category:** Running Kick (`B` while running for agile fighters — replaces single static `dropkick` frame!)
- **Match Frequency:** High (3–6× per match)
- **Eligible Roster:** `cruiser` & agile `heavy` ONLY (gated OFF for `super_heavy` via `can_use_dropkick()` — Bret, Owen, HBK, Macho, Mr. Perfect, Booker T, Rock, Sting, Isabel)
- **Limb Wear Zone:** `torso` (`+6.0` wear) | **Outcome:** Knockdown (`fall` -> `down`), attacker lands flat & rolls smoothly to feet
- **Target Timing (60 Hz):** `38 ticks` (`0.63s`) — Takeoff `0–5`, Airborne Double-Boot `6–18`, Crash Landing `19–26`, Kip/Roll-Up `27–37`

### Keyframe Breakdown (6 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Spring Takeoff | `00–05` | `dk_launch` | `idle` | Explosive two-foot jump twisting torso sideways (`z` climbs to `44`) |
| **Double-Boot Strike** | `06–18` | `dk_extend_1`, `dk_extend_2` | `vic_chest_blast` | Full horizontal scissor extension, both boots slam sternum/jaw |
| Mat Crash | `19–26` | `dk_land_back` | `fall` | Attacker drops cleanly onto shoulder blades (`z=0`, light mat bounce) |
| Roll-Up Recovery | `27–37` | `dk_roll_up` -> `idle` | `down` | Fluid athletic roll back to fighting stance (zero jarring snap!) |

- **Audio & FX:** `dive_whoosh` (`t=3`), `kick` (`t=9`), `mat` (`t=20`), motion after-image trail during `06–18`.

---

## 8. Shoulder Block / Running Tackle

- **Category:** Running Collision / Opening Test-of-Strength Spot
- **Match Frequency:** High (3–6× per match — iconic opening rope-run sequence)
- **Eligible Roster:** All 25 legends (`super_heavy` & `powerhouse` win mutual shoulder-block collisions cleanly!)
- **Limb Wear Zone:** `torso` (`+4.5` wear) | **Outcome:** Defender bounces straight down (`fall` -> `down`); against `super_heavy` with armor, smaller attacker bounces off!
- **Target Timing (60 Hz):** `26 ticks` (`0.43s`) — Drop Shoulder `0–5`, Collision Drive `6–14`, Follow-Through `15–25`

### Keyframe Breakdown (4 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Tuck & Charge | `00–05` | `shblock_tuck` | `idle` / `rope_run` | Attacker tucks chin and leads squarely with deltoid shoulder |
| **Body Clash** | `06–14` | `shblock_drive` | `vic_chest_impact` | Full torso-to-torso collision; visible shockwave ring at chest level |
| Ricochet / Fall | `15–25` | `shblock_brake` -> `idle` | `fall` -> `down` | Victor plants boots; loser flies back cleanly onto mat |

- **Audio & FX:** `lockup` + `slam` (`t=8`), chest-level dust burst & mini shockwave.

---

## 9. Running Bulldog

- **Category:** Running Front/Side Headlock Drop (Irish-Whip Follow-Up / Signature Mid-Match Move)
- **Match Frequency:** High (2–5× per match — huge 80s/90s WWF staple for Bret, HBK, Macho, Austin, Sting)
- **Eligible Roster:** `cruiser` & `heavy`
- **Limb Wear Zone:** `head` (`+7.5` wear) | **Outcome:** Defender crashes **face-down** (`down_prone = True`)!
- **Target Timing (60 Hz):** `52 ticks` (`0.87s`) — Headlock Catch `0–8`, Sprint Stride `9–19`, Leaping Drop `20–29`, **Faceplant Impact `30`**, Roll-Up `31–51`

### Keyframe Breakdown (7 Attacker + 6 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Headlock Clamp | `00–08` | `bdog_grab` | `vic_bdog_bend` | Attacker hooks arm over defender's neck facing the same direction |
| Running Stride | `09–19` | `bdog_run_1`, `bdog_run_2` | `vic_bdog_drag` | 2 quick forward steps dragging bent-over foe across the ring |
| Airborne Leap | `20–29` | `bdog_leap` | `vic_bdog_air` | Attacker leaps legs-forward into seated drop (`z` peaks ~38, `vic_trail=True`) |
| **Faceplant Impact** | `30–34` | `bdog_sit_impact` | `vic_bdog_faceplant` | Attacker lands seated; defender's face slams directly into canvas |
| Roll & Stand | `35–51` | `getup_knee` -> `idle` | `cg_vic_f5_prone` (`down_prone`) | Defender stays prone clutching face; attacker rises cleanly |

- **Audio & FX:** `grab` (`t=3`), `whiff` (`t=20`), `slam_heavy` (`t=30`), `bounce` (`t=34`), mat bounce (`115.0`).

---

## 10. Lou Thesz Press & Mounted Punches

- **Category:** Running Tackle into 3-Hit Mounted Ground-and-Pound (Signature Brawler / Austin / Hogan Comeback!)
- **Match Frequency:** High (2–4× per match for brawlers & fiery babyfaces)
- **Eligible Roster:** `brawler` & `allrounder` (Stone Cold, The Rock, Hogan, DDP, Piper, Cena)
- **Limb Wear Zone:** `head` (`+8.5` wear) | **Outcome:** High-energy crowd comeback (`+14` Momentum), defender stays `down`
- **Target Timing (60 Hz):** `74 ticks` (`1.23s`) — Flying Leap `0–11`, **Tackle Crash `12`**, Rapid Mounted Punches `18` / `28` / `38`, Pop-Up `46–73`

### Keyframe Breakdown (7 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Flying Tackle | `00–11` | `thesz_leap` | `vic_thesz_caught` | Attacker leaps waist-high with knees straddling defender's torso (`z=36`) |
| **Mat Tackle** | `12–17` | `thesz_mount` | `vic_thesz_pinned` | Both hit the mat cleanly with attacker mounted on defender's chest |
| Rapid Right-Left-Right | `18–45` | `thesz_punch_l`, `thesz_punch_r` | `vic_thesz_hit_l`, `vic_thesz_hit_r` | 3 snappy alternating downward haymakers (mini-sparks & head-snaps on each hit!) |
| Fired-Up Stand | `46–73` | `getup_push` -> `idle` | `down` | Attacker pops off chest with fired-up stance; crowd erupts! |

- **Audio & FX:** `dive_whoosh` (`t=2`), `slam` (`t=12`), `punch_1` (`t=18`), `punch_2` (`t=28`), `punch_3` (`t=38`), `crowd_pop` (`0.70`), commentary trigger `"comeback"`.
