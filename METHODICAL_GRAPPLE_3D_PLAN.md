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

**Carry-overs:**
- The referee slides rather than walks (Phase 3 locomotion).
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
