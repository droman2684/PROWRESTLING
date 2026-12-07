# Empire Pro Wrestling 3D — Signature Finisher Design Tracker

Persistent tracker across conversations for designing, reviewing, and implementing bespoke AAA 3D finishers for all **36 live 3D legends**.

**Status Key:** `PENDING` | `IN REVIEW` | `APPROVED` | `IMPLEMENTED`

---

## Batch 1 (Implemented — 2026-12-06)

### 1. HULK HOGAN — **ATOMIC LEG DROP** (`hogan`, `impact`)
- **Current In-Game State (Implemented):** Bespoke live 3D `atomic_leg_drop` in `grapple_library.py` with 4-beat choreography (Big Boot -> Rope Rebound -> 61.6" High Vertical Leap & Horizontal Leg Drop -> Fist-Pump Pop-Up), downed-opponent `FIN` trigger (skips Beat 1 straight to rebound), 90s flashbulb surge, heavy chalk shockwave VFX, and Gorilla Monsoon call. Verified in `tests/test_finisher_batch1_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

### 2. THE UNDERTAKER — **TOMBSTONE PILEDRIVER** (`undertaker`, `impact`)
- **Current In-Game State (Implemented):** Bespoke live 3D `tombstone_piledriver` in `grapple_library.py` (Throat-Slash Tease -> Over-Shoulder Scoop -> Belly-to-Belly Inverted Hang -> Straight Drop onto BOTH Knees), eerie house-light dip (`u_house -> 0.42`) + bell/gong sting, iconic kneeling **Rest In Peace** crossed-arms pin cover (`_live_rip_pin` + `RIP_PIN_MOVES`), and Undertaker Gorilla/Brain commentary. Verified in `tests/test_finisher_batch1_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

### 3. BRET "THE HITMAN" HART — **SHARPSHOOTER** (`bret`, `submission`)
- **Current In-Game State (Implemented):** Full 3-beat choreographed entry inside `evaluate_submission_pair("sharpshooter")` (`0.00-0.45s` Step-Through & Cross Ankles -> `0.45-1.05s` 180-degree Counterclockwise Turnover -> `1.05s+` Deep Sit-Down Torque Crank + automatic near-rope crawl reach), plus downed-opponent `FIN` trigger support. Verified in `tests/test_finisher_batch1_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

---

## Batch 2 (Implemented — 2026-12-06)

### 4. MACHO MAN RANDY SAVAGE — **MACHO ELBOW DROP** (`macho`, `impact`)
- **Current In-Game State (Implemented):** Bespoke live 3D `macho_elbow_drop` in `grapple_library.py` (Scoop Slam Setup -> Top-Rope Ascent & Iconic Double-Finger Sky-Point Pose -> Soaring Horizontal Diving Macho Elbow Drop -> Ready-to-Pin Crouch), downed-opponent `FIN` trigger (skips Beat 1 straight to ascent), flashbulb surge, and Gorilla Monsoon call. Verified in `tests/test_finisher_batch2_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

### 5. ULTIMATE WARRIOR — **GORILLA PRESS** (`warrior`, `impact`)
- **Current In-Game State (Implemented):** Bespoke live 3D `gorilla_press` in `grapple_library.py` (Warrior Snarl -> Deep Scoop -> 2-Pump Towering Overhead Military Press with `overhead_press` surface-socket IK -> Forward Press Drop -> Rope Rebound & Big Running Splash Climax), secondary drop VFX + flashbulb surge, and Warrior Gorilla/Brain commentary. Verified in `tests/test_finisher_batch2_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

### 6. SHAWN MICHAELS — **SWEET CHIN MUSIC** (`hbk`, `impact`)
- **Current In-Game State (Implemented):** Bespoke live 3D `sweet_chin_music` in `grapple_library.py` (3-Stomp Tuning Up The Band with rhythmic mat pulse -> Explosive High Superkick to the jaw with strike spark VFX -> Timber Collapse flat onto back -> Ready-to-Pin Crouch) and flashbulb surge. Verified in `tests/test_finisher_batch2_gate.py`.
- **Status:** `IMPLEMENTED`
- **Dan's Notes / Decisions:** Approved as recommended (2026-12-06).

---

## Batch 3 (In Review — 2026-12-06)

### 7. RIC FLAIR — **FIGURE-FOUR** (`flair`, `submission`)
- **Current In-Game State:** Has a static seated `figure_four` hold pose in `grapple_library.py`, but snaps straight into the locked hold without the shin-wrap and spinning Figure-Four lock-in transition.
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Downed opponent (near feet) OR standing foe (quick chop/shin-kick knockdown into setup) at 100% Momentum (`F`/`RB` or `Stick Up + X`).
  2. **Beat 1 (`0.00–0.45s`) — Shin-Wrap Setup:** Flair grabs the opponent's left ankle, steps over, and wraps their left leg tightly behind his knee while the victim kicks supine on the mat.
  3. **Beat 2 (`0.45–1.05s`) — Iconic 360° Spinning Figure-Four Lock-In:** Flair spins smoothly around the trapped leg, crossing the opponent's right shin over the left thigh into the classic Figure-Four shape and dropping straight down to the mat.
  4. **Beat 3 (`1.05s+`) — Deep Lean-Back Bridge & Heel Rope Leverage:** Flair bridges back with pulsating pressure waves while the victim slaps the canvas; if near the ropes, Flair reaches back to grab the bottom rope for dirty Nature Boy leverage!
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

### 8. STING — **SCORPION DEATH DROP** (`sting`, `impact`)
- **Current In-Game State:** Maps to generic front-facelock `ddt` in `grapple_library.py` instead of a true behind-the-back Inverted Facelock DDT!
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Standing opponent at 100% Momentum (`F`/`RB`, dizzy `X`, or Lock-Up `X`).
  2. **Beat 1 — Stinger Howl & Spin Behind:** Sting lets out a fierce chest-beat/howl, spins smoothly behind the dazed opponent, and clamps an **Inverted Facelock** under their chin (both facing the same direction, victim arched far backward over Sting's hip!).
  3. **Beat 2 — Dramatic Inverted Arch Hang:** Brief hang with victim staring at the rafters and Sting raising his free arm high before the drop.
  4. **Beat 3 — Explosive Inverted DDT Impact:** Sting shoots his legs forward and crashes flat onto his back, driving the back of the opponent's head straight into the canvas with heavy shockwave, chalk burst, and Sting Gorilla/Brain commentary!
  5. **Finish / Follow-Up:** Sting pops smoothly onto one knee glaring over the flattened foe ready to cover.
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

### 9. VADER — **VADER BOMB** (`vader`, `impact`)
- **Current In-Game State:** Maps to generic `powerbomb` in `grapple_library.py` instead of the iconic corner slingshot splash (*"IT'S VADER TIME!!"*).
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Standing or downed opponent at 100% Momentum (`F`/`RB`, dizzy `X`, or Lock-Up `X`).
  2. **Beat 1 — Powerhouse Knockdown Setup (when standing):** Heavy short-arm slam planting the opponent flat near the corner (skipped if already downed).
  3. **Beat 2 — "IT'S VADER TIME!" Salute & Middle-Rope Slingshot Bounce:** Vader flashes his iconic V-fingers salute, climbs onto the middle rope gripping the top turnbuckles, and bounces with 450 lbs of force!
  4. **Beat 3 — 450-lb Slingshot Vader Bomb Splash:** Massive horizontal splayed splash launching off the ropes and crushing straight down across the victim's ribs with earthquake-grade canvas depression, max camera shake (`3.10`), huge chalk plume, and Vader commentary!
  5. **Finish / Follow-Up:** Vader stays heavy across the victim briefly before roaring up to a kneel ready for the 1-2-3.
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

---

## Full 36-Legend Finisher Queue

| # | ID | Wrestler | Finisher | Type | Status |
|---:|---|---|---|---|---|
| 1 | `hogan` | HULK HOGAN | ATOMIC LEG DROP | impact | `IMPLEMENTED` |
| 2 | `undertaker` | THE UNDERTAKER | TOMBSTONE PILEDRIVER | impact | `IMPLEMENTED` |
| 3 | `bret` | BRET HART | SHARPSHOOTER | submission | `IMPLEMENTED` |
| 4 | `macho` | MACHO MAN | MACHO ELBOW DROP | impact | `IMPLEMENTED` |
| 5 | `warrior` | ULTIMATE WARRIOR | GORILLA PRESS | impact | `IMPLEMENTED` |
| 6 | `hbk` | SHAWN MICHAELS | SWEET CHIN MUSIC | impact | `IMPLEMENTED` |
| 7 | `flair` | RIC FLAIR | FIGURE-FOUR | submission | `IN REVIEW` |
| 8 | `sting` | STING | SCORPION DEATH DROP | impact | `IN REVIEW` |
| 9 | `vader` | VADER | VADER BOMB | impact | `IN REVIEW` |
| 10 | `razor` | RAZOR RAMON | RAZOR'S EDGE | impact | `PENDING` |
| 11 | `diesel` | DIESEL | JACKKNIFE POWERBOMB | impact | `PENDING` |
| 12 | `perfect` | MR. PERFECT | PERFECT-PLEX | impact | `PENDING` |
| 13 | `jake` | JAKE ROBERTS | SNAKE DDT | impact | `PENDING` |
| 14 | `dibiase` | MILLION DOLLAR MAN | MILLION DOLLAR DREAM | submission | `PENDING` |
| 15 | `rude` | RICK RUDE | RUDE AWAKENING | impact | `PENDING` |
| 16 | `bulldog` | BRITISH BULLDOG | RUNNING POWERSLAM | impact | `PENDING` |
| 17 | `owen` | OWEN HART | SHARPSHOOTER | submission | `PENDING` |
| 18 | `bambam` | BAM BAM BIGELOW | GREETINGS FROM ASBURY PARK | impact | `PENDING` |
| 19 | `bundy` | KING KONG BUNDY | AVALANCHE SPLASH | impact | `PENDING` |
| 20 | `earthquake` | EARTHQUAKE | EARTHQUAKE SPLASH | impact | `PENDING` |
| 21 | `sid` | SYCHO SID | SYCHO POWERBOMB | impact | `PENDING` |
| 22 | `bossman` | BIG BOSS MAN | BOSS MAN SLAM | impact | `PENDING` |
| 23 | `hawk` | ROAD WARRIOR HAWK | DOOMSDAY DEVICE | impact | `PENDING` |
| 24 | `animal` | ROAD WARRIOR ANIMAL | LOD POWERSLAM | impact | `PENDING` |
| 25 | `ax` | DEMOLITION AX | DEMOLITION DECAPITATION | impact | `PENDING` |
| 26 | `smash` | DEMOLITION SMASH | SMASH POWERSLAM | impact | `PENDING` |
| 27 | `anvil` | JIM NEIDHART | ANVIL FLATTENER | impact | `PENDING` |
| 28 | `irs` | I.R.S. | THE WRITE-OFF | impact | `PENDING` |
| 29 | `jannetty` | MARTY JANNETTY | ROCKER DROPPER | impact | `PENDING` |
| 30 | `brutus` | BRUTUS BEEFCAKE | SLEEPER HOLD | submission | `PENDING` |
| 31 | `duggan` | HACKSAW JIM DUGGAN | THREE-POINT STANCE | impact | `PENDING` |
| 32 | `tito` | TITO SANTANA | FIGURE-FOUR LEGLOCK | submission | `PENDING` |
| 33 | `honky` | HONKY TONK MAN | SHAKE RATTLE & ROLL | impact | `PENDING` |
| 34 | `mountie` | THE MOUNTIE | SHOCK STICK SLAM | impact | `PENDING` |
| 35 | `tatanka` | TATANKA | SAMOAN DROP | impact | `PENDING` |
| 36 | `danroman` | DAN ROMAN | ROMAN POWERBOMB | impact | `PENDING` |
