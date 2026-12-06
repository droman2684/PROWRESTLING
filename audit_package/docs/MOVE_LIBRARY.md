# Fundamental Striking Move Library (22 Moves)

All 22 strikes (6 foundational + 12 expanded + 4 running/Irish-whip counter strikes) live in [`src/render3d/strike_library.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strike_library.py) as reusable, data-driven `StrikeDef` configurations evaluated frame-rate independently (`FPS_REF = 60.0`), with full southpaw stance-mirroring support (`mirror_x=True`).

---

## 1. Master Move Table (60 FPS Reference Timing)

### A. Six Foundational Strikes (Prioritized & Iteratively Polished First)

| # | Move ID | Display Name | Class | Limb | Ant / Exec / Fol / Rec (Total) | Contact (Active Win) | Range (in) | Target Height | Dmg | Stam | Hit Reaction | SFX | Cancel `u` |
|---:|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|
| 1 | `jab` | Left Jab | Quick | `L_hand` | 4 / 5 / 3 / 8 (**20f**, 0.333s) | f9 (`8..11`) | 14–43 | Head (50–74") | 3.2 | 2.8 | `head_light` | `punch_1` | 0.68 |
| 2 | `straight_punch` | Right Straight Punch | Standard | `R_hand` | 6 / 6 / 5 / 10 (**27f**, 0.450s) | f12 (`11..15`) | 14–46 | Head (50–74") | 5.0 | 4.2 | `head_medium` | `punch_2` | 0.72 |
| 3 | `right_hook` | Right Hook | Standard | `R_hand` | 8 / 7 / 5 / 12 (**32f**, 0.533s) | f15 (`13..18`) | 14–44 | Head (50–74") | 6.4 | 5.5 | `head_heavy` | `punch_3` | 0.76 |
| 4 | `front_kick` | Front Kick to Midsection | Standard | `R_foot` | 9 / 8 / 5 / 14 (**36f**, 0.600s) | f17 (`15..20`) | 16–49 | Mid (30–54") | 6.0 | 5.4 | `body_fold` | `kick` | 0.78 |
| 5 | `low_kick` | Low Kick | Quick | `R_foot` | 6 / 7 / 4 / 10 (**27f**, 0.450s) | f13 (`11..15`) | 15–46 | Low (10–32") | 4.4 | 3.8 | `low_buck` | `kick` | 0.74 |
| 6 | `forearm_smash` | Wrestling Forearm Smash | Standard | `R_hand` | 7 / 7 / 5 / 11 (**30f**, 0.500s) | f14 (`12..17`) | 14–44.5 | Head (48–72") | 6.2 | 5.0 | `head_heavy` | `punch_3` | 0.75 |

### B. Twelve Expanded Library Strikes (Upper-Body, Lower-Body & Contextual)

| # | Move ID | Display Name | Class | Limb | Ant / Exec / Fol / Rec (Total) | Contact (Active Win) | Range (in) | Target Height | Dmg | Stam | Hit Reaction | SFX | Cancel `u` |
|---:|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|
| 7 | `left_hook` | Left Hook | Standard | `L_hand` | 8 / 7 / 5 / 12 (**32f**, 0.533s) | f15 (`13..18`) | 14–44 | Head (50–74") | 5.8 | 5.0 | `head_heavy` | `punch_2` | 0.76 |
| 8 | `uppercut` | Uppercut | Heavy | `R_hand` | 10 / 7 / 6 / 14 (**37f**, 0.617s) | f17 (`15..21`) | 13–42 | Head (48–74") | 7.2 | 6.2 | `head_snap_up` | `punch_3` | 0.78 |
| 9 | `backhand_chop` | Backhand Chop | Standard | `R_hand` | 8 / 6 / 5 / 11 (**30f**, 0.500s) | f14 (`12..17`) | 14–44 | Chest (40–62") | 5.2 | 4.4 | `chest_chop` | `chop` | 0.74 |
| 10 | `open_hand_slap` | Open-Hand Slap | Quick | `R_hand` | 5 / 5 / 4 / 9 (**23f**, 0.383s) | f10 (`9..13`) | 14–43 | Head (50–74") | 3.6 | 3.0 | `head_light` | `slap` | 0.70 |
| 11 | `overhead_club` | Overhead Clubbing Strike | Heavy | `both_hands` | 11 / 8 / 6 / 14 (**39f**, 0.650s) | f19 (`17..23`) | 14–44 | Head (44–72") | 7.6 | 6.8 | `club_crunch` | `club` | 0.80 |
| 12 | `body_punch` | Body Punch | Standard | `R_hand` | 6 / 6 / 5 / 10 (**27f**, 0.450s) | f12 (`11..15`) | 14–43 | Mid (32–52") | 5.4 | 4.4 | `body_fold` | `body_hit` | 0.72 |
| 13 | `side_kick` | Side Kick | Standard | `R_foot` | 9 / 8 / 5 / 14 (**36f**, 0.600s) | f17 (`15..20`) | 16–49 | Chest (34–58") | 6.4 | 5.8 | `body_fold` | `kick` | 0.78 |
| 14 | `roundhouse_kick` | Roundhouse Kick | Heavy | `R_foot` | 10 / 8 / 6 / 15 (**39f**, 0.650s) | f18 (`16..21`) | 16–48 | Chest (38–66") | 7.4 | 6.6 | `head_heavy` | `kick` | 0.80 |
| 15 | `big_boot` | Big Boot | Heavy | `R_foot` | 12 / 9 / 7 / 17 (**45f**, 0.750s) | f21 (`18..25`) | 16–51 | Head (46–74") | 8.2 | 7.5 | `head_heavy` | `kick` | 0.82 |
| 16 | `superkick` | Superkick | Heavy | `R_foot` | 12 / 8 / 7 / 18 (**45f**, 0.750s) | f20 (`18..24`) | 16–51 | Head (48–74") | 8.8 | 8.0 | `head_heavy` | `superkick` | 0.84 |
| 17 | `knee_lift` | Knee Lift | Standard | `R_knee` | 6 / 6 / 5 / 11 (**28f**, 0.467s) | f12 (`10..15`) | 12–38 | Mid (28–50") | 5.8 | 4.6 | `body_fold` | `kick` | 0.74 |
| 18 | `standing_stomp` | Standing Stomp | Contextual | `R_foot` | 10 / 7 / 5 / 12 (**34f**, 0.567s) | f17 (`15..20`) | 6–34 | Ground (0–18") | 5.0 | 4.0 | `body_fold` | `stomp` | 0.78 |

### C. Four Running & Irish-Whip Counter Strikes (`RUNNING_ORDER`)

| # | Move ID | Display Name | Class | Limb | Ant / Exec / Fol / Rec (Total) | Contact (Active Win) | Range (in) | Target Height | Dmg | Stam | Hit Reaction | SFX | Cancel `u` |
|---:|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|
| 19 | `running_lariat` | Running Lariat | Heavy | `R_hand` | 8 / 7 / 6 / 14 (**35f**, 0.583s) | f15 (`12..18`) | 12–52 | Head (44–72") | 8.0 | 7.0 | `head_heavy` | `punch_3` | 0.80 |
| 20 | `running_big_boot` | Running Big Boot | Heavy | `R_foot` | 9 / 8 / 7 / 16 (**40f**, 0.667s) | f17 (`15..22`) | 14–54 | Head (46–74") | 8.4 | 7.6 | `head_heavy` | `kick` | 0.82 |
| 21 | `flying_forearm` | Flying Forearm Smash | Standard | `R_hand` | 8 / 8 / 6 / 14 (**36f**, 0.600s) | f16 (`13..19`) | 14–52 | Head (48–76") | 7.0 | 6.0 | `head_heavy` | `punch_3` | 0.80 |
| 22 | `dropkick` | Dropkick | Heavy | `R_foot` | 9 / 8 / 7 / 18 (**42f**, 0.700s) | f17 (`15..22`) | 16–54 | Chest (34–66") | 7.6 | 7.2 | `head_heavy` | `kick` | 0.84 |

### D. Player Directional Move-Selection Bindings (`prototype.py` / `strikes.py`)

- **Neutral `A`**: `jab` → `straight_punch` → legend heavy (`right_hook` / `forearm_smash` / `overhead_club`)
- **`Toward + A`**: `forearm_smash` (or `backhand_chop` for `perfect` / `owen`)
- **`Away + A`**: `body_punch` (step 0/1) or `uppercut` (step 2)
- **Neutral `B`**: legend kick kit (`front_kick`, `low_kick`, `big_boot`, `superkick`, `side_kick`, `knee_lift`)
- **`Toward + B`**: `big_boot` (`hogan` / `warrior`) or `side_kick`
- **`Away + B`**: `superkick` (`owen` / `perfect`) or `roundhouse_kick`
- **Running `A` / `B`**: `running_lariat`, `flying_forearm`, `running_big_boot`, `dropkick`
- **Close Range `B` (`< 28 in`)**: `knee_lift` | **Grounded `A`/`B`**: `standing_stomp` | **Southpaw (`[S]` in Striking Lab)**: `mirror_x=True`

---

## 2. Biomechanical Breakdown by Move

### Punches & Upper-Body Wrestling Strikes
1. **`jab` (Left Jab)**: Fast linear lead-hand snap with short 2.2 in lead step-in (`lead_step_y`), rear boot firmly anchored (`0.00 in` XY slide), pelvis/chest X-factor rotation (`25.9°`), left shoulder protraction (`+2.8 in`), right guard locked tight by the right cheek, and brisk 8-frame recoil.
2. **`straight_punch` (Right Straight Punch)**: Classic orthodox cross — weight shifts right into coil (`pelvis_yaw -14°`, `chest_yaw -22°`), rear heel pivots (`rear_pivot = 1.0`) driving hips `+22°` and chest `+34°` forward, right fist drives straight down the pipe while left guard tucks protectively.
3. **`right_hook` (Right Hook)**: Deep coil right (`-18° / -30°`) with elbow lifting into the horizontal plane (`pole_r = (0.92, 0.36, 0.12)`), explosive hip-first whip (`+28° / +40°`), curved circular impact silhouette across the jaw, and controlled follow-through without chest clipping.
4. **`left_hook` (Left Hook)**: Mirror-mechanics lead hook loading left (`+16° / +28°`) before snapping hips/chest `-26° / -38°` with elevated left elbow pole and protected right chin guard.
5. **`uppercut` (Uppercut)**: Deep knee dip (`com_dz = -4.2 in`) and rear-hip load followed by vertical leg extension (`knee_R` 101°→150°), rising uppercut path under the opponent's chin, triggering upward `head_snap_up`.
6. **`forearm_smash` (Wrestling Forearm Smash)**: Iconic pro-wrestling European/brawler forearm — low-outside coil with lead step-in (`+2.6 in`), elbow driving up and across so the meaty forearm strikes the jaw before carrying dramatically across the left shoulder.
7. **`backhand_chop` (Backhand Chop)**: Open-hand morph (`hand_fist = (1.0, 0.0)`), wide chest-opening windup (`-20° / -36°`, `32.9°` X-factor), knife-edge horizontal sweep across opponent's sternum triggering `chest_chop` recoil.
8. **`open_hand_slap` (Open-Hand Slap)**: Fast open-hand disrespect slap (`23f`, `hand_fist = (1.0, 0.0)`) with crisp torso snap and rapid recovery.
9. **`overhead_club` (Overhead Clubbing Strike)**: Classic double axe-handle (`both_hands`) — both clenched fists hoist high above the forehead as the torso extends slightly backward, then crash downward onto the opponent's neck/traps (`club_crunch` reaction).
10. **`body_punch` (Body Punch)**: Athletic level change (`com_dz = -4.4 in`, knees flexing to `93°–103°`) driving a compact shovel-hook into the solar plexus (`body_fold`).

### Kicks, Knees & Ground Strikes
11. **`front_kick` (Front Kick to Midsection)**: Weight locks onto planted left boot (`0.00 in` XY slide, `0.38 in` Z drift), right knee chambers cleanly high in front, hip thrusts sole-first into the midsection (`torso_lean = -10°` counterbalance), followed by controlled re-chamber before planting.
12. **`low_kick` (Low Kick)**: Quick shin/instep whip into the opponent's lead thigh (`low_buck` reaction); support foot pivots `-48°` outward; bypasses high standing guard.
13. **`side_kick` (Side Kick)**: Support foot pivots `-94°`, hips turn fully side-on (`pelvis_yaw +72°`), knee chambers across the centerline, and the heel/blade thrusts straight into the ribs with `-22°` lateral torso counterbalance.
14. **`roundhouse_kick` (Roundhouse Kick)**: High outside knee chamber (`pelvis_yaw` turning over to `+62°`, `42.0°` hip-shoulder separation) whipping the shin/instep horizontally across the chest/head line with `-23°` counterbalance roll.
15. **`big_boot` (Big Boot)**: Heavyweight theatrical stopper (`45f`) — deep anchor over the left boot, torso leans back `-18°` with wide counterbalancing arms as the right boot rises sole-first to face height (`+4.4 in` forward drive).
16. **`superkick` (Superkick)**: Iconic *Sweet Chin Music* side-thrust (`45f`) — `-100°` support pivot, `+80°` hip turn, `-26°` lateral counter-lean, high chin-level sole snap, and dramatic follow-through hold.
17. **`knee_lift` (Knee Lift)**: Close-range clinch knee (`12–38 in`) — open hands (`hand_fist = (0.0, 0.0)`) reach forward to frame the opponent's collar/neck and pull downward as the pelvis thrusts forward and the tightly bent right knee (`38°–48°`) drives into the gut.
18. **`standing_stomp` (Standing Stomp)**: Contextual grounded-target strike (`target_height = "ground"`) — weight anchors on the left boot while the right knee hoists high above the grounded opponent, head pitches down `+24°` tracking the target, and the sole slams straight down onto the torso.

---

## 3. Per-Legend Playable Strike Kits (`src/render3d/strikes.py`)

In live 3D matches (`play3d.py` / `exhibition3d.py`), each legend draws from a distinct pro-wrestling strike personality kit:

| Legend | Combo Step 0 / 1 Specials | Heavy Step-2 Kit (`_HEAVY_PUNCH_KIT`) | Standing Kick Kit (`_KICK_KIT`) |
|---|---|---|---|
| **Hogan** (`hogan`) | `jab`, `straight_punch` | `right_hook`, `overhead_club`, `forearm_smash` | `big_boot`, `front_kick`, `low_kick` |
| **Warrior** (`warrior`) | `jab`, `straight_punch` | `overhead_club`, `forearm_smash`, `right_hook` | `big_boot`, `front_kick`, `knee_lift` |
| **Bret** (`bret`) | `jab`, `straight_punch` | `forearm_smash`, `uppercut`, `left_hook` | `front_kick`, `low_kick`, `side_kick` |
| **Owen** (`owen`) | `jab`, `straight_punch` / `backhand_chop` | `forearm_smash`, `backhand_chop`, `left_hook` | `superkick`, `side_kick`, `low_kick` |
| **Perfect** (`perfect`) | `jab` / `open_hand_slap`, `straight_punch` / `backhand_chop` | `backhand_chop`, `right_hook`, `forearm_smash` | `superkick`, `front_kick`, `low_kick` |
| **DiBiase** (`dibiase`) | `jab` / `open_hand_slap`, `straight_punch` | `forearm_smash`, `right_hook`, `open_hand_slap` | `low_kick`, `front_kick`, `knee_lift` |

Close range (`< 28 in`) automatically contextualizes kicks into `knee_lift`, post-punch combo kicks into `roundhouse_kick`/`side_kick`, grounded opponents into `standing_stomp`, and style flags into `uppercut` or `body_punch`.
