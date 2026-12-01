# Methodical Grapple + Real-Time 3D Overhaul Plan

**Date:** 2026-11-30
**Reference:** screen recording `Screen Recording 2026-11-30 102607.mp4`. It is 3:17 of high-angle, sim-style puroresu gameplay, recorded at 2x playback, so about 6:47 of match time.
**Goal:** move from the current arcade side-view (WrestleFest-style, L/R facing, health bars, mash grapples) to a slower, methodical, timing-based grapple game with 3D characters. Mechanics are in the same genre as the reference; all art, names and arena branding stay original.

---

## Progress

**Phase 1 (3D test) is done (2026-11-30).** Phases are numbered 1-10 here; the table in §5 calls this "Phase 0".

**Build the bodies** with `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python tools/blender3d/export_wrestlers.py`.
- Output: `assets/models3d/wrestler_{cruiser,heavy,super,referee}.npz`, about 1.5 MB each, about 4 s per build.
- Bodies are CC0 MakeHuman through MPFB, with a 52-bone rig.
- Boot shells have rounded toe boxes.
- Trunks, kneepads, hair and the referee's shirt and trousers are painted in the shader from rest-pose position, so their edges are smooth.

**Runtime** lives in `src/render3d/`:
- `rig_solver.py`, copied from Baseball Pro.
- `poses.py`: stance, walk, circle step, collar-and-elbow tie-up with IK hand targets, and the referee idle.
- `arena.py`: placeholder ring, barricade and crowd.
- `renderer.py`:
  - ModernGL with dual-quaternion skinning
  - skin wrap/SSS shading
  - 2048 PCF shadow map
  - orthographic high 3/4 camera
  - 4x MSAA

**Demo:** `launch_3d_demo.bat` or `src/demo3d.py`. It can run live, write `--shots` screenshots, or run `--bench`. Screenshots are in `screenshots/3d/`.

**Gate:** `tests/test_render3d_phase1_gate.py` passes and is registered in `run_all_gates.py`.
- 720p with 3 bodies runs at an average of 7.8 ms per frame (about 128 fps).
- The CPU rig solve is about 2 ms per body and is the main cost. It needs optimising before 6+ body modes (rumble, 6-man).

**Classic 2D game:** untouched (`main.py` does not import `render3d`).

**Phase 2 (ring and camera) is done (2026-11-30).**

**Arena:** built in Blender by `tools/blender3d/export_arena.py`, giving `assets/models3d/arena_classic.npz` (about 14k tris).
- Padded mat, rolled apron lip and textured apron skirt.
- Padded posts and turnbuckles.
- Steel steps, tiled ringside mats, steel-rail barricade, tiered risers and a hanging banner.
- Shared measurements live in `src/render3d/ring_spec.py`.

**Art:** `tools/make_arena_textures.py` paints the mat canvas, apron and banner. It's all original: our FPS emblem plus fictional sponsors (Ironclad, Thunder Cola, Nighthawk).

**Ropes:** `src/render3d/ropes.py` makes the 12 strands damped wave strings. `press()` and `kick()` are the hooks for later sim phases. The mesh only rebuilds while the ropes are moving.

**Crowd:** `tools/bake_crowd_atlas.py` renders our own 3D bodies into a sprite atlas: 16 variants × sit/clap/cheer × 8 angles, baked in about 3 s. `src/render3d/crowd.py` seats about 1,280 instanced billboards facing the ring. `renderer.excite` (0..1) drives how many clap or stand.

**Camera:** `src/render3d/camera.py` CameraDirector keeps a fixed broadcast angle.
- It pans and zooms with critically damped springs.
- It frames the ring with the crowd visible.
- For floor fights it follows the action outside, widens the shot and aims down at floor height.

**Performance:** 720p with crowd, ropes and 3 bodies runs at about 7.8 ms per frame (about 129 fps).

**Gate:** `tests/test_render3d_phase2_gate.py` passes and is registered in `run_all_gates.py`.

**Phase 3 (free facing) is done (2026-11-30).**

The real `MatchSimulation` now has two sim styles (`src/sim_style.py`), chosen by `cfg["sim_style"]`:
- `classic` (default): the original game, untouched.
- `sim3d`: the 3D game.

**`sim3d` ring:** `SquareRing` gives a square ring with equal units on both axes (2.75 sim px per inch, centred on the classic world). It has the same method interface as the classic ring. Ringside props are not placed yet.

**Facing shim** (`main.py` Wrestler):
- `facing` keeps its "L"/"R" API, backed by `facing_angle`.
- Classic only ever holds 0 or π.
- Free facing keeps its angle when the same side is re-asserted and mirrors it on a side flip.
- Helpers: `forward()`, `set_facing_angle()`, `face_toward()`, and `_turn_toward()` (rate-limited).

**`sim3d` gameplay:**
- Opponent lock turns smoothly (300°/s), and backpedal is judged against the facing vector.
- Walk speed is 128 px/s on both axes, about 41% of classic.
- Rope runs go in any direction at 0.74× speed and rebound off all four sides (corner crashes included).
- Strikes and root-motion lunges follow the facing vector.
- `take_hit` pushes straight away from the attacker.
- Hit, reach and ground boxes rotate (`collision_shapes.LocalBox.to_world(fwd=)`).
- Range gates use true distance (`sim_style.in_reach`, `ai_brain._near`), and the AI faces targets fully.

**Pair frames** (`src/pair_frame.py`): each interaction stores a frame angle (initiator → other). Its classic x-axis rules run with the participants rotated into that frame, then rotated back. Bodies pushed past the ropes are nudged inside, anchor included. So every existing grapple, throw, pin, submission, whip and kickout works at any angle with no changes to the Classic code.

**Playable:** `launch_3d_play.bat` / `src/play3d.py` runs P1 vs CPU singles on the real sim, drawn in 3D.
- `render3d/sim_bridge.py` maps sim state to one representative pose per state, builds looks from roster colour and weight class, and provides camera-relative controls and rope feedback.
- Headless screenshots and benchmarks: `--shots` / `--bench`.

**Gate:** `tests/test_render3d_phase3_gate.py` (27 checks) passes and is registered.

**Full suite:** see the session notes. The four gates that failed on the original code before Phase 3 are `opening_scene`, `rc3_rc4` (Blender's Python on PATH, encoding), `full_16frame` and `royal_rumble_moves`.

**Phase 4 (lock-up) is done (2026-11-30).** `sim3d` matches use grapple mode `SIM` (`src/sim_grapple.py`).

**Tie-up:** after the chest clash, a hidden window runs from 0.16 to 0.46 s, with the sweet spot at 0.31 s.
- An in-window press closest to the sweet spot wins.
- An early press is shoved off.
- If nobody presses by 0.85 s, the tie-up is a stalemate.
- Presses on the same tick are settled by power, speed and condition, never by slot order.
- There is no mash and no meter; only the first press counts.

**Moves:**
- The button sets the tier: A = weak, B = medium, X = strong, FIN = finisher (needs full momentum), Y = Irish whip.
- The stick (neutral / toward / away) picks the variant from that tier of the wrestler's classic or signature kit.
- The success chance rises with the defender's wear (damage, stamina, dizziness) against the tier's need, shifted by the power/mass matchup.
- A failed move is reversed into the defender's weak move (65%) or blocked.
- Rear grabs skip the contest.
- The CPU times its press by difficulty and picks the strongest tier likely to land, with occasional overreach.

**Phase 5 (positions) is done (2026-11-30).** See `src/sim_positions.py`.

**Downed opponent:** the move set depends on where you stand.
- **Head:** A pull-up, B fist drop, X camel clutch, Y elbow drop.
- **Feet:** A stomp, B knee drop, X Boston crab, Y leg drop.
- **Side:** A stomp, B elbow drop, X cover, Y leg drop.

**Seated:** the last 35% of a knockdown (at least 0.45 s) is spent sitting up, with its own options: pull-up, stomp, camel clutch from behind, elbow drop.

**Other positions:**
- Corners: corner-stun into the 10-punch, superplex or splash.
- Rear: waistlock moves.
- Running: counters and catches.
- Apron and floor: existing behaviour, now in any direction.

**Ring-out:** `sim3d` counts to 20 at one number per second; Classic still counts to 10. `sim_bridge.draw_count_overlay` shows big count numbers through the new `renderer.draw_overlay` pass.

**Gate:** `tests/test_render3d_phase45_gate.py` (33 checks) passes and is registered.

**Phase 6 (no HUD) is done (2026-11-30).**

**HUD:** 3D play starts with no health bars and no damage numbers in the title. F1 toggles optional broadcast bars (`sim_bridge.draw_hud_bars`).

**Selling** (`sim_style`):
- `sim3d` knockdowns last 1.25× longer.
- Get-ups run from 0.7 s fresh to about 3.2 s spent (by wear²).
- Poses: `poses.hurt_stance` / `hurt_walk` hunch, drop the guard, hold the gut, sway when badly hurt and limp, and `poses.breathe` heaves harder with wear.
- Sweat sheen already scales with damage.

**Count numbers:** big pin numbers pop over the referee's head as each count lands, then fade. The ring-out count sits at the top. Both go through `renderer.draw_overlay`.

**HUD-free escapes** (`sim_grapple.escape_attempt`):
- Kick out by pressing just before the referee's hand comes down on the next count. The window is about 0.52 s fresh and 0.22 s beaten.
- Submission struggles break the hold per press, with odds from the escape width.
- A miss costs a 0.48 s lockout.

**Phase 7 (appearance) is done (2026-11-30).**

**Builds:** 8 Blender builds: cruiser, cruiser_tall, heavy, heavy_round, heavy_muscle, super, giant, referee. Each has separate face, short-hair and long-hair parts, plus paint parameters for boot top, chest line and face.

**Looks** (`render3d/appearance.py`):
- The build comes from weight class, height, power and speed.
- Scale comes from roster height, clamped to 0.93-1.07.
- Attire colour comes from the roster colour.
- Hair, facial hair, attire and trim are deterministic but varied, and generic (no likenesses).

**Shader attire:**
- Trunks, long tights, or a singlet with straps.
- Waistband trim colour.
- Wrist tape on/off.
- Facial hair (stubble, mustache, goatee, beard) from the skin-detail beard mask.

**Create-a-Legend 3D:** `launch_3d_create.bat` / `src/create3d.py` edits body, height, skin, hair, hair colour, facial hair, attire, attire / trim / boots / kneepad colours, and wrist tape on a turntable preview. Looks save to `appearance3d.json`, which every 3D match reads.

**Gate:** `tests/test_render3d_phase67_gate.py` (25 checks) passes and is registered.

**Phase 8 (move library) is done (2026-11-30).**

**Source data:** `tools/move_inventory.py` runs every throw through the real sim and records each tick's poses, heights, offsets and grip. That covers 75 throws and 455 distinct pose names.

**Pose library** (`render3d/move_poses.py`):
- Each pose name is classified into a body class: held, bent, lifted, horizontal, inverted, arc, landed face up or face down, seated, kneel, perch; and for the attacker grip, lift, bridge, cover, sit, kneel, air, strike, run, climb, taunt.
- Coverage is 100% with zero fallbacks.
- Airborne victims rotate by move family: the suplex family goes over (0 → 180 → 270°), slams land on the back, the bulldog / cutter / stunner family lands face first.
- The attacker's hands are IK-placed on the victim's grip points (collar, waist, facelock, wrist, cradle, shoulder, overhead).
- Holds and covers (pin cover, Boston crab with legs folded, camel clutch, abdominal stretch, finisher holds), pull-ups and ground drops have their own poses.

**Blender inspection:** `tools/export_move_anim.py "<MOVE>"` exports solved per-tick skeletons, and `tools/blender3d/import_move_anim.py` rebuilds both wrestlers as rigged, keyframed meshes in a `.blend`.

**Gate:** `tests/test_render3d_phase8_gate.py` passes.

**Phase 9 (AI and rating) is done (2026-11-30).**

**Match acts** (`sim_ai.py`):
- Feeling out: the first ~75 s while fresh. The CPU circles, caps at medium moves, and plays with low aggression.
- Control.
- Finishing: opponent ≥55% damage, or a long match.

**CPU behaviour:**
- Act-paced gaps between actions: 3.0 / 2.4 / 1.8 s.
- A ground planner walks to the head, feet or side (or behind a seated opponent) by plan, then uses that position's move.
- CPU moves are drawn from wider tier pools and avoid its last 3 moves.

**Pacing:**
- `sim3d` damage is scaled at every damage-increment site (`sim_dmg_scale` 0.32; Classic stays exactly 1.0).
- Holds force a tap-out only at ≥70% damage.
- CPU-vs-CPU singles average about 8-10 game minutes and build from weak to strong moves.

**Rating** (`sim_rating.py`): build (weak→strong over time), drama (near-falls, reversals), variety, pace (8-15 min) and swings, minus a capped repetition penalty. It is shown at match end and replaces the classic stars for 3D matches in the app's results.

**Gate:** `tests/test_render3d_phase9_gate.py` passes.

**Phase 10 (modes and cleanup) is done (2026-11-30).**

**Royal Rumble:** 10, 20 or 30 entrants only, in both styles (`rumble_manager.RUMBLE_SIZES`, `coerce_rumble_size`).
- The select screen's "SIZE / ENTRY" row cycles size × entry slot.
- Booked rumbles are 30-man.
- In 3D, entrants come in from inside the side ropes, eliminations work over all four sides, and Rumble wrestlers use lighter damage pacing (0.75) so rumbles keep moving.
- A 10-man 3D rumble finishes in about 5 game minutes and a 20-man in about 10.

**Modes on the square ring:**
- Tag: `set_tag_geometry` swaps the tag tables per match; apron partners stand by their corner.
- Steel cage: a front wall is climbable, and the 3D cage is drawn around the ropes.
- Ladder: the ladder can't tip outside the ring; ladder and belt are drawn.
- Climbing poses for cage, ladder and turnbuckle; eliminated rumblers fall to the floor.

**Main app:**
- Options → **MATCH VIEW: CLASSIC 2D / SIM 3D** (persisted). `apply_match_view` stamps every launched match (exhibition, career, tournament, booking, PPV, rematch).
- Sim style is no longer sticky between matches; rematches keep their style.
- `present3d.py` swaps the window to OpenGL for 3D matches, with camera-relative held and button input. Pause and results screens draw over the 3D view.
- Leaving the match restores the 2D window.
- Dev hooks: `FPSPW_MATCH_VIEW`, `FPSPW_AUTOSTART`, `FPSPW_QUIT_AFTER`.

**Release:** 3D assets are bundled via `assets/`. The 3D modules, `moderngl` and `glcontext` are in the hidden imports, and asset paths are frozen-safe. The dry-run validates.

**Performance:** the rig solver's fast vector paths cut it from 1.9 to 1.5 ms per body. A 3D rumble with 7 bodies averages 11.7 ms per frame.

**Gate:** `tests/test_render3d_phase10_gate.py` passes.

**Carry-overs (Phases 8-10):**
- A real PyInstaller build hasn't been run (dry-run only).
- 3D matches skip ring entrances.
- Instant replay is Classic-only.
- The commentary ticker and 2D callouts aren't drawn over 3D.
- Booking-sim rumbles use a 30-man field sample.

**Carry-overs (Phases 6-7):**
- There is no breathing sound effect yet.
- The long hair is a single draped sheet (no physics).
- Faces vary only by skin, facial hair and hair; there are no face-shape sliders yet.
- The crowd atlas was not re-baked with the new builds.

**Carry-overs (Phases 4-5):**
- The CPU doesn't yet walk to the head or feet on purpose (Phase 9 AI).
- `sim3d` has aprons on two sides only (classic `apron_l` / `apron_r` zones).
- Pin count numbers and a hidden HUD come in Phase 6.

**Carry-overs:**
- The referee still uses its classic positioning logic, so it stands off to one side.
- Throws show placeholder poses until Phase 8.
- Ringside props, the cage, ladder, rumble and tag are not adapted to `sim3d` yet (Phase 10).
- The referee slides rather than walks.
- Wrestlers on the far-side floor are partly hidden by the ring at this angle, the same as in the reference.
- The crowd uses one shared body shape.
- Stance hands are too open and reach too far.
- Referee sleeve stripes swirl near the armpit.
- Mat logo and crowd are placeholders (Phase 2).
- Hair comes in one cropped style.

---

## 1. What the video shows (observed)

| Area | Observation | Current FPS:PW |
|---|---|---|
| Camera | High 3/4 overhead, roughly 35-40° down, ring rotated so its edges run diagonally. Orthographic feel. The camera pans to follow the action and frames ringside/floor when the action goes outside. | Fixed low side view, ring edges horizontal |
| Facing | Free movement on the ring plane. Wrestlers face 8+ directions and circle each other. | `facing` is `"L"`/`"R"` only (`main.py:412`) |
| HUD | **None** during play. Damage is read from body language: slow get-ups, staggering, kneeling, hand on head. The only overlays are the big floating pin count (1-2) and the ring-out count (1…20). | Portrait bars, SP bars, move-name popups |
| Lock-up | Wrestlers walk in and meet in a collar-and-elbow tie-up. About 0.3-0.5 s later one of them wins on **timing**, not mashing, and the move fires straight away. Many lock-ups end in a quick strike exchange or a shove instead of a big move. | `approach → mash/TIMING → choose → throw` with a visible meter and a choose window |
| Move tiers | Early match: chops, forearms, snapmares, body slams. Mid match: suplexes, back drops. Late match: bombs and pins. Big moves only land on worn-down opponents. | 4-tier tables keyed on hard `damage` thresholds (33/66) |
| Pacing | Walking speed is slow. Each move takes about 1.5-3 s with long sell/recovery. Get-ups take 2-4 s. Lots of "feeling out" circling and selling between exchanges. | Arcade-fast, short recoveries |
| Ground game | The attacker stands at the downed opponent's **head** or **feet**. Different positions give different options: pull up, stomp, submission, pin, or seated/rear positions. | Ground strikes, a pin, and limited ground grapples |
| Pins | Cover, then the ref slides in. Kick-out depends on damage, spirit and timing. A big numeric count floats over the ref. | Pin with spirit kick-out (`combat_rules.py:67-72`) |
| Outside | Brawling on the floor and the apron, rolling back in under the ropes, and a 20 count shown as big numbers. | Ring exit/apron exist, no 20-count presentation |
| Referee | The ref moves to stay in view, gets down for pins and points out counts. | 12-pose ref |
| Graphics | Smooth 3D-rendered bodies with sculpted muscle and shading. Paired moves are tightly synced (hands on the opponent's head/waist, bodies inverted over the shoulder). | AI-generated #FF00FF 2D sheets, ~2.1 GB of assets |

Dense frame checks (lock-up at 0:19-0:24, slam at 0:36-0:40) confirm the main loop: **approach → tie-up (~10-15 frames) → winner's move → long sell → slow recovery → circle → repeat.**

---

## 2. Graphics decision: use the baseball game's real-time 3D path, with Blender as the source

The baseball project (`E:\FrontPageSportsBaseballPro`) has three render paths. Its **current default is real-time 3D**:

- `src/render/gl3d.py` is a ModernGL renderer. The default is `preferences.get("renderer","3d")`.
- `src/render/rig_solver.py` is numpy-only IK and pose retargeting, about 0.15 ms per player. It does dual-quaternion skinning and Catmull-Rom/slerp blending.
- `assets/models/athlete_v1.npz` (5.2 MB) is a CC0 MakeHuman body with the 53-bone game_engine rig, exported from Blender 5.2 by `tools/export_realtime_3d_athlete.py`.
- Uniform colours are applied in shaders, using material IDs.
- Its pre-rendered sprite path (16 facings, Cycles bakes) still works, but it hit 2.5 GB atlases, 20-60 s startup, and the 2D bank fell behind every time a new clip was added.

**Recommendation: real-time skinned 3D, not pre-rendered sprites.** Wrestling is the worst case for sprite baking:

- **Paired moves.** Pre-rendering needs `moves × facings × attacker/defender role × body builds × frames`. For example, 200 moves × 8 facings × 2 × 3 builds × ~30 frames comes to about 288k cells. In real time each paired move is a single clip pair played on two rigs from one shared root.
- **Flexibility.** Real time gives free facing and any camera zoom or pan. Slow-motion replay, hit-stop, weight-class scaling and Create-a-Legend body sliders also come for free.
- **Size.** Animations become kilobytes of keyframes, not gigabytes of PNGs.
- **Proven.** The renderer, rig, skinning and Blender export already exist and run on this hardware. We port them; we don't invent them.

**Blender is still central.** It is where the body, attire, ring, arena and crowd are built and exported. It is also where paired moves are previewed and polished.

**Decided 2026-11-30:**
- **Art style:** smooth, shaded 3D bodies like the reference video, rendered at full resolution. There is no low-res or toon pass on the new path.
- **Classic mode:** the current 2D sprite game stays as a selectable "Classic" mode. The 3D path is the new default.
- **Ring presentation:** match the reference's layout:
  - a high 3/4 overhead camera with the ring rotated diagonally
  - a light-blue mat with large printed mat logos
  - white/grey ropes and padded corner posts
  - black apron skirt, ringside floor mats and a steel-rail barricade
  - a crowd in tiered seating behind the rail
  - a hanging banner and corner pads

  All logos, decals and banners are our own (FPS:PW and fictional sponsors), never the reference's promotion or sponsor marks.

Fallback: if real time misses frame budget on target PCs, the same clips can be baked through the baseball Blender sprite path (`render_human.py`). That only costs extra work for the specific moves that need it.

---

## 3. Target gameplay design (original, genre-standard mechanics)

### 3.1 Movement and facing
- Free 2D ring-plane movement with continuous facing angle (`self.facing_rad`). The renderer snaps to it or interpolates.
- Slower base walk (about 55-60% of current), with a separate run button. Wrestlers auto-face their target within a cone while walking, so circling is natural.
- Compatibility shim: `facing_sign` (+1/-1, derived from the angle relative to the camera) during migration, so the old code that keys on `"L"/"R"` keeps working.

### 3.2 Lock-up (the core loop)
1. Contact by walking into the opponent → shared **tie-up** pose (0 input frames).
2. A hidden **timing window** opens a few frames after contact (configurable, default 6-12 frames from the tie-up).
   - Press a move input inside the window and you win the lock-up.
   - Press **too early** and you lose priority: the opponent wins, or you get shoved off.
   - If neither presses, there's a stalemate: break, shove, or a random strike.
   - When both press inside the window, the one closer to the sweet spot wins. Ties are broken by stats and stamina, with no button-order bias (reuse `_resolve_timing_contest`, `match_manager.py:643`).
3. **No mashing and no visible meter** by default. Accessibility options keep the current MASH and visible TIMING cursor modes.
4. The winner's move is chosen **by the input pressed** (direction + button = weak/medium/strong). That removes the separate `choose` phase.

### 3.3 Move success instead of hard tiers
- Each move has a `tier` (weak/medium/strong/finisher). When the attacker attempts it, success depends on the **defender's current state** (damage, stamina, limb wear) against the attacker's power and technique.
- A strong move on a fresh opponent usually **fails**: it's blocked, reversed, or turns into a weak counter. That is what makes matches build up naturally (weak → medium → strong).
- This replaces the 33/66 thresholds in `grapple_moves_v2.resolve_front_grapple_move`. Keep the snapshot struct (`MoveSelectionSnapshot`) for determinism.

### 3.4 Positions and grapple contexts
- Standing front, standing rear, and the **corner** (opponent against the turnbuckle) plus top rope.
- **Ground: head side / feet side**. A downed opponent's orientation picks between two move lists. Pull-up, cover, and submission all come from the position, not a global button.
- Seated (opponent sitting up), running (attacker or defender), apron, and outside on the floor.
- Each context has its own small move list with 4 buttons × weak/medium/strong. These become data tables in `moves.py`.

### 3.5 Hidden damage model and selling
- Keep `damage`, `stamina` and the 3-zone limbs. Add **breathing** (short-term stamina that refills while idle and drops from running and strong moves) and **spirit** (momentum that drives comebacks and kick-outs; replaces the finisher meter).
- **The HUD is off by default.** State is shown through animation instead: get-up duration scales with damage, wrestlers stagger or hold the damaged limb, take a kneeling recovery, and breathe heavily (both an idle layer and audio).
- Optional "Broadcast HUD" toggle (the current bars) for accessibility and arcade mode.

### 3.6 Pins, submissions, counts
- Pin: ref arrival, then a big floating number. Kick-out is a short timing press whose window shrinks with damage, with a spirit bonus (reuse the `PIN_*` constants).
- Submissions: a hold-pressure tug, rope breaks by distance to the rope, and the limb zone feeds the submission chance.
- Ring-out: a 20 count with big numbers, and rolling in under the bottom rope resets it.

### 3.7 Pacing targets (tunable in `combat_rules.py`)
| Metric | Current (approx.) | Target |
|---|---|---|
| Walk speed | 1.0× | 0.55-0.6× |
| Tie-up to resolution | ~2.2 s mash | 0.25-0.5 s timing |
| Weak/med/strong move duration | short | 1.0 / 1.8 / 2.5-3.5 s |
| Get-up (fresh → spent) | short | 1.0 → 4.5 s |
| Average singles match | — | 8-15 game minutes |

### 3.8 AI ("match psychology")
- There are three phases: feeling out (strikes, weak grapples, circling), control (medium moves, limb targeting, submissions) and finishing (strong moves when they will succeed, pins, finisher).
- The CPU uses the **same timing window**, with reaction accuracy by difficulty. It uses the same success model, so it doesn't throw bombs it can't land.
- `match_rating.py` rewards build-up (weak→strong progression, near-falls, comebacks) and penalises spam.

---

## 4. Animation pipeline for paired moves

Built on the baseball model: poses are **joint positions plus IK constraints solved onto the rig** (`pose_retarget.py` / `rig_solver.py`).

1. **Move DSL** (`src/anim3d/moves/*.py`). Each paired move holds:
   - a shared `pair_root` (position and facing)
   - attacker and defender keyframe tracks (joint targets or bone rotations) at 30 or 60 Hz
   - **contact constraints** (e.g. `atk.hand_L → def.neck` for frames 4-18), solved by IK each frame so different body sizes still connect
   - event markers (`impact`, `damage`, `sfx`, `camera_shake`, `cancel_window`, `reversal_window`) feeding the existing `anim_manifest` timeline bus
   - the defender's end state (`down_face_up`, `down_face_down`, `seated`, `corner`…) and end offset
2. **Blender preview/edit loop**: `tools/blender/preview_move.py` loads both rigs, plays the DSL clip, and lets you tweak keys. It writes the result back to the DSL or to a `.npz` clip.
   - Optionally import mocap (CMU/Mixamo for solo strikes and idles; video-to-mocap tools for reference moves), then clean it up on the same rig.
3. **Runtime**: `MoveEngine` plays both tracks from `pair_root`, applies the contact IK, and hands the final sim state back. The sim stays authoritative: animations report events, and the sim decides results.
4. **Solo set first** (idle, walk/run cycle, strikes, sells, get-ups, breathing). Then the ~20 most common paired moves, then the rest of the 199-move registry (`MASTER_GRAPPLE_MOVE_REGISTRY.md`).

---

## 5. Phased implementation

| Phase | Scope | Exit criteria |
|---|---|---|
| **0. 3D spike** (1-2 wk) | Port `gl3d.py`, `rig_solver.py` and the athlete export into `src/render3d/` behind a `renderer=3d` flag. Add `moderngl` and `numpy` to requirements. Two wrestlers and a ref on a simple ring mesh, high 3/4 orthographic camera, idle/walk only. | 60 fps at 1280×720 with 3 skinned bodies on the dev PC. Headless screenshot test. |
| **1. Ring and camera** | A Blender-built ring in the reference layout (§2 "Ring presentation"): diagonal ring, light-blue mat with large mat logos, white/grey ropes with sag/bounce, padded posts, black apron, floor mats, steel-rail barricade, tiered crowd as instanced billboard cards. All decals are original, and each arena theme is a swap of mat, apron, rope and banner textures. Follow and zoom camera framing both wrestlers and going to the floor when needed. | Visual parity with the reference framing and ring look. Ropes and barricade occlude correctly. |
| **2. Sim facing refactor** | Continuous facing, the `facing_sign` shim, and collision/hitbox/anchor code converted to angle-based. Slower locomotion constants. | All 42 existing gate tests pass on the shim. New facing tests. |
| **3. Lock-up and success model** | Tie-up state, hidden timing window, direction+button move choice, success/reversal model. Retire the `choose` phase in the default mode. | Deterministic tests of window edges, ties, early-press penalty and AI parity. |
| **4. Positions** | Ground head/feet, corner, rear, seated, apron/outside contexts and their data tables. Pins and submissions retimed. 20-count ring-out. | A match can be played start to finish in the 3D view with about 40 moves. |
| **5. Hidden HUD and selling** | Breathing/spirit, damage-scaled get-ups, selling idles, big-number overlays, HUD toggle. | A playtest checklist: damage state is readable without bars. |
| **6. Appearance** | Per-wrestler body morph recipes (MakeHuman sliders for height, mass and muscle), attire as material-ID meshes with shader colours, hair/face variants. Create-a-Legend sliders. | The full roster renders in 3D with distinct silhouettes. |
| **7. Move library build-out** | Author the remaining moves through the DSL and Blender preview, in priority order from the registry. | Coverage report (extend `anim_manifest` auditor) at 100% for the default kits. |
| **8. AI and rating** | Psychology phases, limb targeting, rating rewards. | CPU-vs-CPU matches average 8-15 min with natural build-up. |
| **9. Modes and cleanup** | Tag, cage, ladder, rumble, career and others on the 3D path. Keep the 2D sprite path as a selectable **Classic** mode (its own arcade rules, HUD and mash grapples), with the 3D sim game as the default. Release build (`tools/build_windows_release.py`) bundles shaders and models. | All gates green. Release build runs on a clean PC. |

Phases 0-1 and 2-3 can run in parallel (graphics and sim are separate).

---

## 6. Risks and open questions
- **Two-body contact quality** is the hardest part. Contact IK covers size differences; extreme pairs (super-heavy vs cruiser) may need per-move special cases.
- **Animation volume**: about 200 paired moves is the main cost. Doing it data-first with a DSL and procedural keyframes keeps it scriptable. Mocap cleanup is optional.
- **Art style** (decided): smooth 3D bodies like the reference, and the 2D game stays as Classic mode. Running two render paths means mode-select code must not leak 3D-only state into Classic, so gate tests should cover both.
- **Dependencies**: `moderngl` plus `numpy` need an OpenGL 3.3 GPU. The release build must bundle them, and a software fallback is the existing 2D path.
- **Branding**: build mechanics in the reference's genre. Don't copy its arena art, logos, UI or character likenesses.

## Look & Animation Overhaul (after the second reference clip, 2026-11-30)

Feedback: wrestlers don't look like the real legends; motion feels plastic and stiff. Plan:

1. **Look pass** — DONE.
   - Closer camera: min half-height 86 in, so wrestlers are ~1/3 of the screen.
   - Baked muscle-definition / cavity shading (`tools/bake_body_shading.py`, re-run automatically by the exporter).
   - Tanned, richer skin; darker fill; harder key light; oily sweat lobe; cool back-rim; soft contour line.
   - Singlets cut at the thigh.
2. **Per-wrestler bodies** — DONE.
   - Each active legend has their own MakeHuman body (`export_wrestlers.LEGENDS` -> `wrestler_legend_<id>.npz`): real height plus individual shoulders, lats, arms, chest, belly, neck and head shape.
   - Skull-hugging procedural hair: horseshoe (Hogan), mane (HBK, Bret, Warrior), afro (Andre), feathered (Flair), buzz (Rock, Cena).
   - Horseshoe mustache; Warrior face paint.
   - Build meshes load on demand.
3. **Wrestling stance** — DONE.
   - `poses.wrestling_stance`: crouched, hunched, guard at chest height. Weight shift over planted feet, knee bounce, hand fidgets and breathing; each wrestler has their own crouch, guard and rhythm.
   - `side_shuffle`: circling without crossing the feet. `stalk`: guarded in-ring walk.
   - The hurt stance builds on the new stance.
   - The bridge picks shuffle vs. stalk from the movement direction relative to facing.
   - Every pose change eases in (`sim_bridge.smoothed_pose`): 0.10 s for locomotion, 0.035 s for actions.
4. **Motion capture** — DONE.
   - `tools/mocap_import.py` reads CMU ASF/AMC (raw files in `tools/mocap_cmu/`; credit in `assets/anim3d/CREDITS.txt`).
   - It retargets by bone direction onto the 17-joint figure at the figure's own bone lengths, cuts seamless gait loops and trims one-shots, writing `assets/anim3d/mocap_clips.npz`.
   - Clips: walk 35_01, run 35_17, hurt walk 91_26, limp 91_24, dazed 91_09, get-up from back 140_08, get-up face down 140_01, punch 143_23, kick 143_24, guard 76_04, climb 143_37.
   - `render3d/mocap.py` samples the clips. `poses.walk/run/hurt_walk/getup/getup_prone/punch/kick/dizzy` use them, with procedural fallback.
   - Walk and run phase follow each clip's stride.
5. **Motion feel** — DONE (`render3d/feel.py`, visual only).
   - Impact hold (3-8 frames, both bodies) and recoil spring away from the blow.
   - Mat thud and rebound on slams; camera shake.
   - Head-lag spring; anticipation dip before lifts.
6. **Grapple choreography** — DONE (`render3d/choreo.py`).
   - The 20 most-used throws, measured from CPU matches, are keyframed: backbreaker, DDT, snapmare, arm drag, back drop, body slam, hip toss, scoop powerslam, snap suplex, belly-to-belly, suplex, piledriver, Russian leg sweep, sidewalk slam, vertical suplex, hair-pull mat slam, atomic drop, chokeslam, German suplex and headbutt.
   - Plus the legends' finishers by family (Stunner, Rock Bottom, AA/F5, press slam, powerbomb, Tombstone).
   - 502 of 504 recorded throw uses are choreographed.
   - Base poses interpolate as joints; rotations and placement interpolate as angles, so bodies stay rigid through flips. After impact the victim settles onto the sim's landing spot.

**Active roster:** only the ids in `assets/roster_active.json` are playable (Hogan, Austin, Rock, Flair, HBK, Bret, Macho Man, Warrior, Cena, Andre).
- The other 38 stay stored in `stored_batches`, ordered by popularity. Move a batch into `active` to add it.
- Stored legends in career ladders, booking seeds and old saves get deterministic active stand-ins (`roster.playable_id`), and `start_match` re-checks every match.
- With 10 active, Rumbles are 10-man and King of the Ring is 8-man; 20/30-man Rumbles and 16-man brackets come back as batches are added.
- `FPSPW_FULL_ROSTER=1` plays or tests with all 48. The legacy content gates run that way, because they validate every stored legend's data.

**Gate:** `tests/test_active_roster_gate.py`.

### Polish pass on the active ten (2026-11-30, after "they need muscles and better skin tones, animations are still very stiff")

Diagnosed from consecutive live frames (`motion_sheet` captures), not guesses.

**Muscles:**
- Individual muscle morphs are pushed past 1 per legend (`export_wrestlers.MUSCLE_BOOST`). Order: Warrior, Rock, Hogan, Cena, Macho, Austin, then Bret and HBK, then Flair and Andre.
- Thigh and arm girth were reduced so limbs don't balloon.
- Body normals are unsharp-masked in the bake (`bake_body_shading.sharpened_normals`, v3), so pecs, delts and abs turn with the light.

**Skin:**
- Natural per-legend tones; no saturation boost.
- Gentle mottling, warm creases (body only), stronger subsurface terminator and less wrap light.
- Tighter highlight with less broad sheen; the skin-detail redness is reduced.

**Motion fixes:**
- *Moonwalking:* legs now follow the body's real travel (`sim_bridge._LOCO`) and blend with the stance by actual speed; collision-blocked wrestlers no longer stride in place.
- *Stuck at the ropes:* the feeling-out circle remembered no direction and dithered. It now has hysteresis (`sim_circle_side`) and drifts to the centre near the ropes.
- *Endless orbit:* feeling out now alternates 5–7 s of circling with ~2.5 s of committing to engage. This keeps act 1 alive and is deterministic (CRC, not `hash`).
- *Contact range:* hand-fighting. Hands reach for the opponent's collar and arms, grips come and go, and the bodies lean in.
- *Tie-up:* `poses.tie_struggle`. The clinch pushes and gives in sync, sways, re-grips and shuffles its feet.
- *After impact:* the attacker eases into his living stance and the victim starts breathing, instead of both holding the last key.
- *On the mat:* `poses.sell_down`. Heavy breathing, a knee drawn up, a hand to the head, half rolls; slower when spent.
- *Turning:* stepping footwork instead of spinning on planted feet.

## Release-candidate plan RC1–RC12 (2026-11-30): animation, collision, moves, likeness

Each RC has its own gate in `tests/` (`test_render3d_rcN_*.py`), registered in `run_all_gates.py`.

| RC | Delivered |
|---|---|
| RC1 body collision | `sim_bodies.keep_off_downed` keeps standing wrestlers off downed / seated bodies, with AI steering round them and capsule-based ground reach. `sim_bridge.separate_bodies` is a 2-pass limb/head capsule solver (grips exempt). Frames with >1.5 in penetration fell from 40% to 0.1%. |
| RC2 foot grounding | `sim_bridge.plant_feet` pins feet in world space and takes lifted steps instead of sliding. Slide fell from 6.5 in/s to 0.02 in/s. |
| RC3 throws v2 | The sim adopts the choreographed landing spot (`sim_grapple.land_on_choreography`; ≤0.02 in) and prone flags face-first landings. Surface grips (`move_poses.SURFACE_GRIPS`), lean-in for low grips, weight transfer under lifted opponents, planted attacker feet. |
| RC4 after-move flow | Landing bump. Victims sell the body part hit (`sell_zone`: back / head / groin). Attackers take a post-move beat by tier (CPU waits; player keeps control). The slowed throw no longer eats the knockdown; `SIM3D_DOWN_MULT` 2.2. |
| RC5 strikes | Snap jab/cross, haymaker, chop, forearm/uppercut, lariat, axe handle, shoulder tackle, big boot, superkick, picked by sim variant then legend flavour (`sim_bridge.strike_kind`). Reactions by blow (head snap, body double-over, chop sell). Corner slump. |
| RC6 finishers | Choreographed: atomic leg drop, Macho / giant elbow drops, Sweet Chin Music (plus existing Stunner, Rock Bottom, AA, Gorilla Press). Figure-four and Sharpshooter hold poses. |
| RC7 layers | `layer_upper` (strikes on the move keep walking legs). Transition-specific fades (`FADE`). Mocap climb cycle and a subtle mocap guard layer in the idle. |
| RC8 likeness | Per-legend MakeHuman face recipes (`LEGEND_FACES`), the Rock's tribal tattoo, coarser facial hair. Faces stay subtle at broadcast distance (0.09–0.25 in RMS apart). |
| RC9 materials | Micro skin texture, tan lines at trunk edges, sweat beads + wet sheen building with the match, satin trunks, leather boots with lace bands. |
| RC10 ring | Referee kneels and slaps the count, checks submissions, walks with the action. Apron partners hold the top rope and reach for the tag. Ropes react to leaning, cornered and bumped bodies. |
| RC11 presentation | Finisher slow-mo around impact (`sim_grapple.presentation_time_scale`), impact zoom kick, bell-intro camera sweep with crowd poses, crowd surges, victory close-up + celebration. |
| RC12 verification | `tools/visual_regression.py` (14 deterministic scenes vs `tests/visual_refs/`), RC gate registration check, release manifest check, a real PyInstaller build. |

AI fix found on the way: target visibility used the 2D screen bounds, which froze both CPUs in the top third of the 3D ring (`ai_brain._in_visible_arena`).
