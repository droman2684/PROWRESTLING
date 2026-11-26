# Move Animation Pack 06 — Corner Turnbuckle & Top-Rope High-Flying (Moves 26–30)

Corner whips (`corner_stun`) and top-rope perches (`top_rope`) produce the biggest crowd pops in wrestling. These **5 moves** turn every corner crash into a showcase broadcast spot while honoring Sprint 2's weight-class aerial gating.

---

## 26. Corner 10-Punch Mount

- **Category:** Corner-Stunned Grapple (`X` on a `corner_stun` foe slumped in the turnbuckle!)
- **Match Frequency:** High (1–3× per match — iconic babyface crowd participation spot!)
- **Eligible Roster:** `cruiser` & `heavy` babyfaces / tweeners (Bret, HBK, Macho, Sting, Austin, Rock, Hogan, Cena, Isabel)
- **Limb Wear Zone:** `head` (`+9.0` wear) | **Outcome:** Interactive rhythmic crowd-count punch flurry (5 fast strikes in arcade pacing = "1-2-3-4-5!" + big leap-off shove!), `+16` Momentum!
- **Target Timing (60 Hz):** `86 ticks` (`1.43s`) — Climb 2nd Buckle `0–14`, 5 Rapid Punches (`18`, `28`, `38`, `48`, `58`), Back-Flip / Hop-Off `64–85`

### Keyframe Breakdown (6 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Buckle Mount | `00–14` | `c10_climb` | `corner_stun` | Attacker steps up onto 2nd turnbuckle straddling stunned defender |
| **Crowd-Count Punches** | `15–63` | `c10_wind`, `c10_punch` | `vic_c10_hit_1`, `vic_c10_hit_2` | High-arc overhead punches with floating `"1!" .. "5!"` crowd callouts! |
| Hop-Off & Slump | `64–85` | `c10_hop_off` -> `idle` | `fall` -> `down` | Attacker hops cleanly down; defender staggers forward and collapses! |

- **Audio & FX:** `rope` (`t=6`), `punch_1`..`punch_3` on beats, escalating `crowd_pop` (`0.40` -> `0.90`), corner pad flex.

---

## 27. Stinger Splash / Corner Avalanche

- **Category:** Running Corner Charge (`A` / `B` while running at a `corner_stun` opponent!)
- **Match Frequency:** High (2–3× per match — signature for Sting, Warrior, Yokozuna, Earthquake, Nash, Sid)
- **Eligible Roster:** All 25 legends (Agile leaping **Stinger Splash** for `cruiser`/`heavy`; massive chest-crushing **Corner Avalanche** for `super_heavy`!)
- **Limb Wear Zone:** `torso` (`+9.0` wear) | **Outcome:** Huge turnbuckle crash (`corner_stun` -> `fall` -> `down`) + ring post rattle!
- **Target Timing (60 Hz):** `48 ticks` (`0.80s`) — Full Sprint `0–10`, Airborne Leap `11–21`, **Turnbuckle Crush `22`**, Bounce-Back `23–47`

### Keyframe Breakdown (5 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Corner Charge | `00–10` | `run` | `corner_stun` | Full-speed sprint directly into corner pad |
| Airborne Splash | `11–21` | `csplash_leap` | `corner_stun` | Arms spread wide, chest soaring horizontally (`z=42`; super-heavies stay low at `z=14`) |
| **Turnbuckle Crush** | `22–28` | `csplash_impact` | `vic_csplash_squash` | Massive compression into turnbuckle pads; ropes whip visibly! |
| Rebound Collapse | `29–47` | `csplash_land` -> `idle` | `fall` -> `down` | Attacker lands cleanly on boots; defender flops forward onto mat |

- **Audio & FX:** `dive_whoosh` (`t=11`), `corner_crash` + `slam_heavy` (`t=22`), `crowd_ooh`, mat bounce (`125.0`), ring rope bounce on both corner walls!

---

## 28. Superplex (Top-Rope Suplex)

- **Category:** Heavy Corner Grapple (High/Critical Damage `X` on `corner_stun` foe!)
- **Match Frequency:** Medium (1× per big match — guaranteed `"HOLY COW!!"` PPV climax spot!)
- **Eligible Roster:** `cruiser` & `heavy` (both wrestlers take minor ring-shaker damage; triggers Instant Replay!)
- **Limb Wear Zone:** `torso` (`+11.0` wear) | **Outcome:** Ring-shaking double crash (`down` for defender, heavy `getup` for attacker), `+22` Arena Heat!
- **Target Timing (60 Hz):** `96 ticks` (`1.60s`) — Hoist to Top Buckle `0–22`, Climb Up `23–40`, Top-Rope Lock & Pause `41–52`, Sky-High Back Arc `53–67`, **Mega Mat Crash `68`**, Both Recover `69–95`

### Keyframe Breakdown (8 Attacker + 7 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Perch & Ascend | `00–40` | `splex_hoist` -> `climb_l`/`climb_r` | `vic_splex_perch` | Attacker seats defender on top turnbuckle (`z=92`) and climbs to 2nd rope |
| Dramatic Apex Lock | `41–52` | `splex_lock_top` | `vic_splex_lock_top` | Both silhouetted high above top rope — brief tense pause as flashbulbs explode! |
| Sky-High Inversion | `53–67` | `splex_arc_1`, `splex_arc_2` | `vic_splex_inv_1`, `vic_splex_inv_2` | Massive soaring suplex arc (`z` peaks ~132, `vic_trail=True`) |
| **Ring-Shaking Crash** | `68–74` | `splex_impact` | `vic_splex_impact` | Maximum mat bounce (`155.0`), camera zoom punch, huge shockwave + dust cloud! |
| Exhausted Recovery | `75–95` | `down` -> `getup_elbow` | `vic_mat_bounce` -> `down` | Both sell the massive impact; attacker rises first to crawl for a cover! |

- **Audio & FX:** `rope` (`t=18`), `lift` (`t=46`), `slam_finisher` (`t=68`), `crowd_ooh` + `crowd_pop` (`1.0`), `atmosphere.add_heat(28.0)`, Instant Replay trigger!

---

## 29. Flying Crossbody

- **Category:** Top-Rope Dive (`A` from `top_rope` vs standing opponent)
- **Match Frequency:** High for agile legends (2–4× per match)
- **Eligible Roster:** `cruiser` & agile `heavy` (`can_use_springboard` / non-`super_heavy` — HBK, Macho, Owen, Bret, Sting, Booker T, Isabel)
- **Limb Wear Zone:** `torso` (`+7.5` wear) | **Outcome:** Sweeping horizontal mid-air takedown (`down`) — attacker lands directly across chest ready for instant pin (`X`)!
- **Target Timing (60 Hz):** `44 ticks` (`0.73s`) — Launch `0–8`, Soaring Horizontal Star `9–24`, **Mid-Air Catch Crash `25`**, Roll-Through `26–43`

### Keyframe Breakdown (5 Attacker + 4 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Turnbuckle Launch | `00–08` | `xbody_launch` | `idle` | Springing diagonal leap off top turnbuckle (`z=96`) |
| Horizontal Soar | `09–24` | `xbody_soar` | `idle` / `vic_brace` | Full stretched sideways body press, arms out wide (`motion trail`) |
| **Collision & Roll** | `25–33` | `xbody_impact` | `vic_xbody_caught` | Attacker wraps across defender's chest, bowling them flat to canvas |
| Pin-Ready Recovery | `34–43` | `pin_cover` -> `idle` | `down` | Seamless transition into immediate pin opportunity! |

- **Audio & FX:** `dive_whoosh` (`t=2`), `slam` (`t=25`), `crowd_pop` (`0.65`), mat bounce (`108.0`).

---

## 30. Frog Splash / Five-Star Diving Splash

- **Category:** Top-Rope High-Impact Dive (`B` from `top_rope` vs downed opponent)
- **Match Frequency:** Medium-High (1–3× per match for high-flyers)
- **Eligible Roster:** `cruiser` & `highflyer` (HBK, Macho, Owen, Booker T, Sting, Isabel; RVD/Eddie homage!)
- **Limb Wear Zone:** `torso` (`+9.5` wear) | **Outcome:** Huge splash impact (`down` + extended stun); attacker sells rib-bounce recoil cleanly!
- **Target Timing (60 Hz):** `50 ticks` (`0.83s`) — Skyward Spring `0–10`, Mid-Air Frog Tuck `11–20`, Full Extension Drop `21–31`, **Belly Crash `32`**, Rib-Clutch Bounce `33–49`

### Keyframe Breakdown (6 Attacker + 3 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| High Spring | `00–10` | `frog_launch` | `down` | Explosive upward leap (`z` peaks ~134!) |
| Mid-Air Frog Tuck | `11–20` | `frog_tuck` | `down` | Classic knees-and-elbows pulled tightly together at apex! |
| Snap Extension | `21–31` | `frog_extend` | `down` | Arms and legs snap fully straight downward (`motion trail`) |
| **Crash & Recoil** | `32–40` | `frog_impact` -> `frog_bounce` | `vic_mat_bounce` | Attacker bounces off defender's midsection clutching ribs (classic RVD/Eddie sell!) |
| Recovery | `41–49` | `getup_knee` -> `idle` | `down` | Attacker rolls straight into cover position |

- **Audio & FX:** `dive_whoosh` (`t=3`), `slam_finisher` (`t=32`), `crowd_ooh` + `crowd_pop` (`0.90`), mat bounce (`135.0`).
