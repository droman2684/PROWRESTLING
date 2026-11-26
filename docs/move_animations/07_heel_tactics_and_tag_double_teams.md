# Move Animation Pack 07 — Heel Dirty Tactics & Tag Team Double Teams (Moves 31–35)

Sprint 2 introduced **Babyface / Heel alignment**, **Ref-watched foul DQs**, and **Ring-General Heel AI**, while Career Mode now features a full **WWF Tag Team Championship Ladder**. These **5 moves** bring heel heat and Tag Team double-teams to life!

---

## 31. Low Blow *(Behind Referee's Back)*

- **Category:** Dirty Heel Foul Grapple / Counter (`X` / Foul slot — triggers instant Ref Warning / 2-Strike DQ if watched!)
- **Match Frequency:** High for heels (1–3× per match whenever Ref is bumped or facing away!)
- **Eligible Roster:** `heel` & `dirty_heel` trait legends (Ric Flair, Roddy Piper, Ted DiBiase, Jake Roberts, Rick Rude, Scott Hall, Owen)
- **Limb Wear Zone:** `torso` (`+6.0` wear) | **Outcome:** Instant **DIZZY / KNEELING COLLAPSE** (`down` or `dizzy` + `-14%` defender momentum, `+10%` heel momentum!)
- **Target Timing (60 Hz):** `34 ticks` (`0.57s`) — Sneak Glance / Drop `0–8`, Uppercut Mule-Kick/Forearm `9–15`, **Low Impact `16`**, Crumple Sell `17–33`

### Keyframe Breakdown (5 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Drop & Glance | `00–08` | `lblow_drop` | `grapple_lock` | Heel drops to one knee with sneaky glance toward Referee |
| **Upward Drive** | `09–16` | `lblow_strike` | `vic_lblow_jolt` | Sharp upward forearm swing straight between legs; defender rises onto tiptoes! |
| Crumple Sell | `17–26` | `lblow_smirk` | `vic_lblow_kneel` | Defender clutches groin, eyes wide, slowly collapsing to knees |
| Finish State | `27–33` | `idle` | `down` | Heel dusts hands off cleanly as crowd boos! |

- **Audio & FX:** `punch_3` (`t=16`), `impact_grunt_heavy`, `crowd_boo`, `ref_whistle` if `ref.is_watching(...)`, commentary trigger `"grapple_foul"` (Brain defends it as "inadvertent!").

---

## 32. Eye Poke / Eye Rake *(Dedicated 60 Hz v2 Upgrade)*

- **Category:** Standing / Grapple Dirty Heel Momentum Stopper (Upgrades legacy `throws16` Eye Rake)
- **Match Frequency:** High for heels (2–4× per match — shuts down babyface comebacks!)
- **Eligible Roster:** `heel` & `dirty_tech` (Ric Flair, Roddy Piper, Ted DiBiase, Jake Roberts, Rick Rude, Yokozuna)
- **Limb Wear Zone:** `head` (`+4.0` wear) | **Outcome:** Non-knockdown blinded stumble (`hit` / `dizzy`), instant momentum steal (`+8` heel, `-6` face)
- **Target Timing (60 Hz):** `36 ticks` (`0.60s`) — Cheeky Distraction `0–8`, Open-Hand Rake `9–16`, **Swipe Impact `17`**, Blinded Stumble `18–35`

### Keyframe Breakdown (5 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Fakeout / Reach | `00–08` | `erake_wind` | `grapple_lock` | Heel fakes right hand then whips spread fingers across brow |
| **Face Rake** | `09–17` | `erake_swipe` | `vic_erake_flinch` | Clear raking arc across defender's eyes (`atk_in_front=True`) |
| Blinded Stumble | `18–29` | `erake_laugh` | `vic_blinded_1`, `vic_blinded_2` | Defender covers eyes with both hands stumbling backward blindly |
| Reset | `30–35` | `idle` | `hit_stagger` | Sets up instant heel takedown or roll-up! |

- **Audio & FX:** `whiff` (`t=12`), `punch_1` (`t=17`), `crowd_boo`, ref warning if watched.

---

## 33. Back Rake & Hair-Pull Mat Slam

- **Category:** Cheap Heel Heat-Getter (Standing Rear / Ground Hair-Pull Transition)
- **Match Frequency:** Medium-High for heels (2–3× per match)
- **Eligible Roster:** `heel` & `tweener` (Ric Flair, HBK, Piper, Rude, Hall, Nash, Jake Roberts, Isabel)
- **Limb Wear Zone:** `head` (`+5.0` wear) + `torso` (`+3.5` wear) | **Outcome:** Cheap knockdown (`down`) + heavy heel crowd heat (`crowd_boo` + Arena Heat `+8`)
- **Target Timing (60 Hz):** `44 ticks` (`0.73s`) — Hair Grab `0–9`, Drag & Rake `10–21`, **Whip-Back Mat Slam `22`**, Heel Pose `23–43`

### Keyframe Breakdown (5 Attacker + 5 Defender Poses)
| Beat | Ticks | Attacker Pose | Defender Pose | Notes |
|---|---:|---|---|---|
| Fistful of Hair | `00–09` | `hairslam_grab` | `vic_hair_yank` | Attacker grabs hair from behind/side, yanking head sharply back |
| Rake & Whip Down | `10–21` | `hairslam_whip` | `vic_hair_arc` | Sharp downward whip flinging defender flat onto their back |
| **Mat Slam** | `22–28` | `hairslam_finish` | `vic_mat_bounce` | Crisp canvas slap (`mat_bounce = 82.0`) |
| Heel Strut | `29–43` | `idle` | `down` | Heel points at booing crowd |

- **Audio & FX:** `grab` (`t=4`), `whiff` (`t=16`), `slam` (`t=22`), `crowd_boo`.

---

## 34. Double Clothesline / Double Shoulder Block *(Tag Team Corner Double-Team)*

- **Category:** Tag Team Corner Double-Team (`A`/`X` near own team corner — replaces generic simultaneous punch in `try_corner_double_team`!)
- **Match Frequency:** High in Tag Team & Tag Career (2–4× per match)
- **Eligible Roster:** All 25 legends (any 2 teammates in `TAG TEAM` mode)
- **Limb Wear Zone:** `torso` (`+7.5` wear) & `head` (`+6.5` wear) | **Outcome:** Synchronized 2-on-1 blast launching victim far across the ring (`fall` -> `down`), `+14` Team Momentum!
- **Target Timing (60 Hz):** `46 ticks` (`0.77s`) — Partner Step-In `0–10`, Twin Arm Lock/Sweep `11–21`, **Synchronized Impact `22`**, Tag Partner Exit `23–45`

### Keyframe Breakdown (5 Legal + 5 Partner + 4 Defender Poses)
| Beat | Ticks | Legal + Partner Poses | Defender Pose | Notes |
|---|---:|---|---|---|
| Corner Trap & Sync | `00–10` | `dt_sync_prep` (both teammates) | `vic_dt_trapped` | Apron partner leans/steps cleanly through ropes alongside legal teammate |
| **Twin Lariat Sweep** | `11–24` | `lariat_extend` (synchronized mirrored arms!) | `vic_lariat_flip` | Both arms connect simultaneously across chest/jaw — huge twin impact spark! |
| Launch & Apron Return | `25–45` | Legal `idle` / Partner `dt_step_back` -> `apron` | `fall` -> `down` | Defender rockets across center ring; partner smoothly hops back behind tag rope! |

- **Audio & FX:** `tag_slap` (`t=4`), `slam_heavy` + `punch_3` (`t=22`), `crowd_pop` (`0.85`), `"DOUBLE TEAM!!"` callout!

---

## 35. Hart Attack / Doomsday Clothesline *(Signature Tag Team Finisher!)*

- **Category:** Tag Team Double-Team Finisher (When Legal Man has `>= 75%` Momentum near corner with Apron Partner!)
- **Match Frequency:** 1× per Tag Team match (signature Tag Career highlight + Instant Replay trigger!)
- **Eligible Roster:** All Tag Teams (signature Hart Foundation **Hart Attack** bearhug + flying lariat!)
- **Limb Wear Zone:** `head` (`+12.0` wear) | **Outcome:** Massive finisher-grade knockdown (`finisher_stun_timer = 7.5s`) — guarantees dramatic Tag Title finishes!
- **Target Timing (60 Hz):** `74 ticks` (`1.23s`) — Partner Bearhug Hold `0–22`, Legal Rope-Rebound Sprint `23–41`, **Flying Lariat Impact `42`**, Separation `43–73`

### Keyframe Breakdown (6 Legal + 5 Partner + 6 Defender Poses)
| Beat | Ticks | Legal + Partner Poses | Defender Pose | Notes |
|---|---:|---|---|---|
| Partner Bearhug Hoist | `00–22` | Partner `hart_bearhug` / Legal `rope_run` | `vic_hart_held` | Partner locks victim's arms in elevated chest-high bearhug facing incoming teammate! |
| Flying Lariat Launch | `23–41` | Legal `hart_fly_lariat` (`z=34`, trail ON) | `vic_hart_held` | Legal man sprints off opposite ropes and launches airborne clothesline! |
| **Devastating Impact** | `42–48` | Legal `hart_hit` / Partner `hart_release` | `vic_hart_whip_flip` | Partner releases on exact contact tick; victim back-flips violently off feet! |
| Pin Setup | `49–73` | Legal `getup_push` -> `idle` / Partner -> `apron` | `vic_mat_bounce` -> `down` | Huge shockwave + camera zoom punch + Instant Replay! |

- **Audio & FX:** `grab` (`t=6`), `dive_whoosh` (`t=34`), `slam_finisher` (`t=42`), `crowd_pop` (`1.0`), Instant Replay `"TAG TEAM FINISHER!!"`.
