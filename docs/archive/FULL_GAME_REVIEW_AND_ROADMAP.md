# Empire Sports Pro Wrestling — Full Game Review & Implementation Roadmap

**Date:** 2026-12-04  
**Scope:** Features, Gameplay, 3D Animations, Navigation & PC UX  
**Codebase Snapshot:** 127 Python modules (~85,205 LOC), 31 live 3D skinned rigs (28 playable legends + referee + 2 harnesses), 75 automated test suites, 23 biomechanical strikes, 12 paired 3D grapple throws + 4 submissions, 9 match modes, 6 promotion rings.

---

## 1. Executive Assessment

**What Is Already Strong:**
- **Deep 3D Combat Foundation:** Real-time ModernGL skinned 3D rendering (`LiveRig`) driven by a deterministic 60 Hz simulation (`MatchSimulation`), with surface-socket hand IK on paired grapples (`0.00 in` max error), skinned-bone strike contact (`<= 1.2 in`), non-wrapping forward single-leg kicks, and an airborne two-boot Irish-whip rebound dropkick.
- **Competitive Wrestling Psychology:** Skill-timed reversals (`TEC`-scaled window + 450 ms anti-spam lockout), active Pin Kick-Out Tension Bar with 2.9 near-fall Fighting Spirit surges, Submission Rope-Crawl + Rope Break, 3-Act pacing, momentum variety (`1.45×` vs `0.55×` spam), and 0–99 7-attribute wrestler ratings (`OVR / PWR / SPD / TEC / TOU / SUB / STM / CHA`).
- **Rich Match Variety:** Regular Singles, 2v2 Tag Team, Steel Cage (with wall escape & pull-down slam), Hell in a Cell (with roof + cell wall collisions), Ladder, Last Man Standing, Falls Count Anywhere, Tables Match, and 20-Man Royal Rumble across 6 promotion rings.
- **New PC Browser Front Office (`web_app.py` + `web_ui/index.html`):** Fast, zero-dependency browser management shell (modeled on `E:\FPSBaseball`) with Tonight's Card inline booking, 12-month × 4-week Calendar, Quick Match, sortable Roster & Move Lists, Rivalries, Titles, and direct 3D match launching.

**Where the Game Still Feels Rough or Incomplete:**
1. **Fragmented Navigation (Two Shells):** The Pygame 3D menu (`exhibition3d.py`) and the new PC Browser Front Office (`web_app.py`) overlap, and several deep Federation features (Tag Teams, 3 Save Slots, Claude AI Booker, Show History / Box Scores, Title Ladder, Settings/Audio/Controls) exist only in the 3D menu or aren't exposed in the PC Browser Desk yet.
2. **3D Match Launch Polish from PC Desk:** Matches launched from the PC Browser Desk via `play3d.py` jump straight into the ring without optional 3D Entrances, an in-match Pause/Move-List overlay, or a rich Post-Match Box Score synced back to the browser.
3. **Animation & Transition Polish:** Full-speed sprint foot-locking (`p95 ~8.0 in` drift), 180° braking/turn recovery steps, airborne dropkick back-bump mat landings (currently recovers straight to standing), corner/apron/weapon pickup animations, and referee 1–2–3 mat-slap sync still have visible room to elevate to broadcast quality.
4. **Move-Set & Specialty Depth:** Standing and front-grapple directional moves (`Direction + A/B/X`) are wired across 5 archetypes, but signature top-rope dives, ground submissions, corner spots, and weapon prompts aren't yet differentiated per archetype.
5. **Roster 3D Coverage:** 28 legends have live 3D rigs; remaining flagship legends in `roster.py` (Austin, Rock, Flair, Cena, Andre, Sting, Lesnar, Goldberg, Mankind, Kane, Piper, Angle) still await GLB imports.

---

## 2. Detailed Pillar-by-Pillar Review

### A. Features & Game Modes
| Area | Current State | Gaps / Opportunities |
| :--- | :--- | :--- |
| **PC Browser Front Office** | Card Builder, 12×4 Calendar, Quick Match, Roster/Ratings/Movesets, Rivalries, Titles, Basic Settings | Missing: **Tag Teams Manager**, **3 Save Slots**, **Show History & Match Box Scores**, **Custom Card Size (+Add/-Remove slot)**, **Claude AI Booker tab**, **Title Ladder launcher**, **Wrestler Ratings Editor** |
| **Match Types (9)** | Singles, Tag, Steel Cage, Hell in a Cell, Ladder, LMS, FCA, Tables, Royal Rumble | Add **Triple Threat / Fatal 4-Way** 3D Exhibition & Federation support; add **Iron Man (timed)** and **Submission Only** stipulations |
| **Federation Simulation** | Monthly PPVs, weekly Monday TV, rivalries, title reigns, auto-sim using `OVR` | Add **Match Box Scores** (damage, reversals, near-falls, move variety, star rating breakdown), **Injury / Fatigue tracking** across weeks, and **Year-End Awards / Hall of Fame** |
| **Audio & Presentation** | WrestleFest YM2151 BGM, crowd pop, commentary triggers | Add **Master / Music / SFX / Commentary volume sliders** & fullscreen/resolution controls in both PC Desk & Pause Menu |

### B. Gameplay & Combat Feel
| Area | Current State | Gaps / Opportunities |
| :--- | :--- | :--- |
| **Controls & Move Sets** | 5-archetype `Direction + A/B/X` standing & front-grapple moves; Irish-whip rebound two-boot dropkick | Differentiate **Top-Rope Dives** (Macho Elbow, Frog Splash, Diving Leg Drop, Crossbody), **Corner Spots**, and **Ground Signatures** by archetype |
| **Difficulty & AI** | 4 tiers (`EASY/NORMAL/HARD/LEGEND`) with tightened `ACT_GAP` and `TEC`-scaled CPU reversals | Add **Adaptive AI sliders** (Reversal Rate, Aggression, Kick-Out Resilience) in PC Desk Settings; verify CPU tag-team hot-tag & cage pull-down behavior |
| **Weapons & Props** | Chair, Kendo Stick, Bell Hammer, Breakable Tables in sim | Clearer 3D HUD pickup prompts (`[X] GRAB CHAIR`), better 3D held-weapon poses, and breakable ringside announce table |
| **Post-Match Feedback** | Banner + star rating in `exhibition3d.py`; silent close in `play3d.py` | Full **Post-Match Summary & Box Score** (winner, time, method, star rating breakdown, reversals, near-falls, variety %) saved to Federation History |

### C. 3D Animations & Visuals
| Area | Current State | Gaps / Opportunities |
| :--- | :--- | :--- |
| **Running & Transitions** | Blocked run = `0.0 cyc/s`, height-scaled stride, improved arm-leg counter-phase | Tighten full-speed sprint foot-lock contact windows (`p95 < 3.5 in`), add explicit **braking catching-step** & **180° pivot plant** |
| **Kicks & Dropkicks** | 0 wrap-around on all 7 single-leg kicks; airborne two-boot dropkick (`kick_leg="BOTH"`, `ground=False`) | Add **back-bump landing + kip-up / roll recovery** after airborne dropkick so wrestlers don't snap upright mid-descent |
| **Referee & Selling** | Live Meshy 3D Referee rig tracking action | Synchronize **Referee drop-to-mat 1-2-3 count slap** animation with pinfall ticks and add dramatic 2.9 near-fall shoulder-up animation |
| **Camera & Broadcast FX** | Smooth camera director + zoom presets (`F2`) | Add subtle **Finisher / 2.9 Near-Fall broadcast zoom**, impact slow-mo polish, and optional **3D Entrances toggle** when launching from PC Desk |

### D. Navigation & PC Ergonomics
| Area | Current State | Gaps / Opportunities |
| :--- | :--- | :--- |
| **Primary Launcher** | Two separate Desktop shortcuts (3D Console Menu vs PC Browser Desk) | Unify around **PC Browser Desk** as primary PC interface with 1-click **"Classic 3D Arcade Menu"** option and embedded PyInstaller support |
| **Card & Match Creation** | Inline dropdown table in browser + portrait modal in 3D | Add **Drag-and-Drop / Quick-Add Match Slot**, **Filter by Face/Heel/Archetype/OVR**, **Randomize Match**, and **Pre-Book Custom Match** directly from any Calendar day |
| **Controls & Onboarding** | Keybinds hardcoded in `sim_core.py` / Pause Move List | Add a **Controls & Settings** tab in PC Browser Desk: visual Keyboard + Gamepad reference, remap bindings, resolution/windowed/fullscreen, audio mixer |

---

## 3. Prioritized Implementation Plan (4 Phases)

### Phase 1 — Complete PC Browser Front Office (True PC Sports-Sim Experience)
*Goal: Make the PC Browser Desk (`src/web_app.py` + `src/web_ui/index.html`) 100% feature-complete so you never need the console menu for management, booking, or setup.*
- **1.1 Full Card & Calendar Power Tools**:
  - Add **`+ Add Match`** / **`× Remove Match`** slot controls on Tonight's Card (2 to 8 matches per show) and **Custom Match Pre-Booking** directly inside any Calendar month/week.
  - Add a **Show History & Box Scores** view inside the Calendar tab (click any completed Monday or Saturday PPV to view full match results, star ratings, and stats).
- **1.2 Tag Teams, Save Slots & Title Ladder in Browser**:
  - Add **Tag Teams** sub-tab under Roster (create/disband teams, book tag matches, crown Tag Champions).
  - Add **3 Federation Save Slots** switcher + **Title Ladder** 7-rung tracker/launcher + **Claude AI Booker** prompt box right in the browser sidebar.
- **1.3 Wrestler Ratings Editor & Controls/Settings Page**:
  - Allow editing any wrestler's `0–99` ratings (`PWR/SPD/TEC/TOU/SUB/STM/CHA`) and saving overrides to `user_ratings.json`.
  - Add **Display / Audio / Controls** panel (Resolution, Fullscreen, AI Sliders, Master/Music/SFX volume, Keyboard & Gamepad Move/Controls Reference).
- **Files:** `src/web_app.py`, `src/web_ui/index.html`, `src/federation3d.py`, `src/ratings.py`, `src/settings_store.py`.

### Phase 2 — Seamless 3D Match Bridge, Entrances & Post-Match Box Scores
*Goal: Launching any 3D match from the PC Browser Desk feels like one cohesive PC game.*
- **2.1 Unified 3D Match Runner (`play3d.py`)**:
  - Add optional `--entrance` flag (toggleable in Quick Match / Tonight's Card) to play 3D ring entrances before the bell.
  - Enable the **Pause Menu (`ESC`) + Move List overlay** inside `play3d.py` (currently only in `exhibition3d.py`).
  - Show a crisp **Post-Match Box Score Overlay** (winner, method, duration, star rating, damage dealt, reversals, near-falls, move variety %) with `ENTER / Click to Return to PC Desk`.
- **2.2 Rich Box Score Sync**:
  - Write full match telemetry into `--result-out`, store it in `FederationState.show_history`, and auto-open the **Match Box Score modal** in the browser when the 3D window closes.
- **Files:** `src/play3d.py`, `src/web_app.py`, `src/web_ui/index.html`, `src/federation3d.py`, `src/render3d/hud3d.py`.

### Phase 3 — Combat & Archetype Depth (Dives, Submissions, Weapons, Multi-Man)
*Goal: Make every wrestler archetype and match stipulation play with unmistakable character.*
- **3.1 Archetype Aerial, Corner & Ground Signatures**:
  - Wire distinct top-rope dives (`Macho Elbow`, `Frog Splash`, `Diving Leg Drop`, `Crossbody`), corner whip follow-ups, and ground submission finishers with limb-wear HUD indicators.
- **3.2 Weapon Polish & Announce Table**:
  - Add clear contextual 3D HUD prompts (`[X] GRAB CHAIR / KENDO / BELL`), improve 3D held-weapon poses, and add breakable ringside announce-table slams.
- **3.3 Multi-Man & New Stipulations**:
  - Expose **Triple Threat**, **Fatal 4-Way**, **Submission Only**, and **Iron Man (5/10 min)** in Quick Match & Federation Booking.
- **Files:** `src/movesets.py`, `src/main.py`, `src/match_modes3d.py`, `src/render3d/hud3d.py`, `src/render3d/sim_bridge.py`.

### Phase 4 — 3D Animation Realism & Broadcast Polish
*Goal: Eliminate remaining visual rough edges in locomotion, landings, and referee drama.*
- **4.1 Running Deceleration, Turns & Sprint Foot-Locking**:
  - Add explicit braking catching-step and 180° pivot plant poses in `footwork.py`, and tighten full-speed sprint foot-lock windows (`p95 < 3.5 in`).
- **4.2 Airborne Dropkick Back-Bump Landing & Recovery**:
  - Add a smooth back-bump mat impact + kip-up / roll-up recovery sequence for `dropkick` (`u=0.58..1.0`) so airborne landings look natural.
- **4.3 Referee Pin-Count Mat Slap & 2.9 Drama Camera**:
  - Animate the 3D Referee dropping to the mat and slapping `1! 2! 3!` in sync with `Interaction.pin_count`, paired with a subtle broadcast camera zoom on finishers and 2.9 near-falls.
- **4.4 Unified Desktop Packaging**:
  - Bundle `web_app.py` + `web_ui/` into `EmpireProWrestling.spec` so the Desktop installer launches the full PC Desk + 3D Engine cleanly out of the box.
- **Files:** `src/render3d/footwork.py`, `src/render3d/strike_library.py`, `src/render3d/sim_bridge.py`, `src/render3d/camera.py`, `EmpireProWrestling.spec`.

---

## 4. Verification Strategy
- Every phase ships with focused automated gate tests (`tests/test_*_gate.py`), zero regressions across the existing 75-suite regression pack, and before/after visual frame checks for any 3D animation or UI change.
