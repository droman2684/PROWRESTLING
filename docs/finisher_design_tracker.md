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

## Batch 2 (In Review — 2026-12-06)

### 4. MACHO MAN RANDY SAVAGE — **MACHO ELBOW DROP** (`macho`, `impact`)
- **Current In-Game State:** `match_grapple_id("MACHO ELBOW DROP")` returns `None` (no bespoke live 3D finisher sequence yet; uses generic fallback).
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Standing or downed opponent at 100% Momentum (`F`/`RB`, dizzy `X`, or Lock-Up `X`).
  2. **Beat 1 — Scoop Slam Setup (when standing):** Crisp slam planting the opponent flat on their back dead-center (skipped if opponent is already downed).
  3. **Beat 2 — Top-Rope Ascent & Iconic Sky-Point Pose:** Macho Man climbs/leaps up to high turnbuckle altitude and hits his unmistakable **double-finger point to the sky** (*"OOOOH YEAH!!"*) as camera sweeps low-to-high and flashbulbs erupt.
  4. **Beat 3 — Soaring Diving Macho Elbow Drop:** High horizontal flying arc, body coiled horizontally with right elbow tucked tight, crashing dead-center across the victim's sternum with heavy canvas spring bounce, chalk shockwave, and Gorilla Monsoon's call.
  5. **Finish / Follow-Up:** Macho rolls off briefly clutching his elbow, pops to a crouch beside the flattened victim ready to hook the leg.
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

### 5. ULTIMATE WARRIOR — **GORILLA PRESS** (`warrior`, `impact`)
- **Current In-Game State:** `match_grapple_id("GORILLA PRESS")` falls back to generic `body_slam` (hip-level scoop slam rather than an overhead military press drop + splash!).
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Standing opponent at 100% Momentum (`F`/`RB`, dizzy `X`, or Lock-Up `X`).
  2. **Beat 1 — Intensity Charge & Deep Scoop:** Warrior snaps a quick ferocious snarl/shake and scoops the opponent straight off their feet.
  3. **Beat 2 — Towering Overhead Military Press (2-Pump Hoist!):** Warrior hoists the opponent **straight overhead at full arm extension** (8+ feet off the canvas!) with two authoritative overhead press pumps while the victim flails helplessly overhead.
  4. **Beat 3 — Forward Gorilla Press Drop:** Warrior hurls them straight down flat onto their back in front of him with massive mat shake and chalk dust burst.
  5. **Beat 4 — Ultimate Running Splash Climax:** Warrior hits the ropes and crashes straight down across their chest with the **Big Running Splash**, landing draped across them ready to hook the leg!
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

### 6. SHAWN MICHAELS — **SWEET CHIN MUSIC** (`hbk`, `impact`)
- **Current In-Game State:** `match_grapple_id("SWEET CHIN MUSIC")` returns `None` (no bespoke live 3D tuned-up-the-band superkick sequence yet).
- **Proposed AAA Finisher Sequence:**
  1. **Setup / Trigger:** Standing or groggy opponent at 100% Momentum (`F`/`RB`, dizzy `X`, or Lock-Up `X`).
  2. **Beat 1 — Tuning Up The Band:** HBK backs off into a crouch and stomps the mat **3 rhythmic beats** (`STOMP! STOMP! STOMP!`) with crowd clap-along as the dazed opponent staggers upright turning straight toward him.
  3. **Beat 2 — Exploding Superkick:** Lightning-fast high extension right-boot superkick straight to the jaw with loud slap-crack SFX, dramatic 6-frame hit-stop freeze, sweat/spark impact burst, and violent whiplash head-snap!
  4. **Beat 3 — Timber Collapse:** Opponent topples straight backward flat like a felled tree with heavy mat thud; HBK drops to a knee / pops upright over them ready for the 1-2-3!
- **Status:** `IN REVIEW`
- **Dan's Notes / Decisions:** *(awaiting feedback)*

---

## Full 36-Legend Finisher Queue

| # | ID | Wrestler | Finisher | Type | Status |
|---:|---|---|---|---|---|
| 1 | `hogan` | HULK HOGAN | ATOMIC LEG DROP | impact | `IMPLEMENTED` |
| 2 | `undertaker` | THE UNDERTAKER | TOMBSTONE PILEDRIVER | impact | `IMPLEMENTED` |
| 3 | `bret` | BRET HART | SHARPSHOOTER | submission | `IMPLEMENTED` |
| 4 | `macho` | MACHO MAN | MACHO ELBOW DROP | impact | `IN REVIEW` |
| 5 | `warrior` | ULTIMATE WARRIOR | GORILLA PRESS | impact | `IN REVIEW` |
| 6 | `hbk` | SHAWN MICHAELS | SWEET CHIN MUSIC | impact | `IN REVIEW` |
| 7 | `flair` | RIC FLAIR | FIGURE-FOUR | submission | `PENDING` |
| 8 | `sting` | STING | SCORPION DEATH DROP | impact | `PENDING` |
| 9 | `vader` | VADER | VADER BOMB | impact | `PENDING` |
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
