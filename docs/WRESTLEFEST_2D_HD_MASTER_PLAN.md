# Empire Sports Pro Wrestling — Arcade-Quality Pure 2D HD Master Plan ("WrestleFest HD")

**Goal:** Build a silky-smooth, 60 FPS, **true arcade-quality Pure 2D wrestling game** modeled on *WWF WrestleFest* (1991) and *Fire Pro Wrestling World*, while **preserving the rich GPU-rendered 3D stadium, ring, lighting, and crowd visual quality** — zero shortcuts, zero clunky 3D IK/clipping, zero blocky 640×360 pixelation.

---

## 1. Why Pure 2D + Pre-Rendered 3D Stadium Plates Is the Winning Architecture

| Problem in Live 3D / Hybrid | How Pure 2D HD ("WrestleFest HD") Solves It |
| :--- | :--- |
| 360° analog turning feels slippery; 8-dir billboards still show angle-snapping | **Crisp Left/Right arcade facing** with 4-way movement and 2-frame snappy turn pivots — zero mush, zero angle-pop |
| Live 3D IK fights foot-sliding, knee pops, and limb clipping on every throw | **12–16 smooth baked frames per move** (24–30 fps playback) with exact pixel foot-anchors — zero sliding, zero pops |
| 8-direction baking eats 8× the atlas space, forcing low frame counts (4–6 frames) | Pure 2D only bakes **1 facing (Right, mirrored for Left)** -> **3× higher frame counts (12–16 frames/move)** in a *smaller*, faster atlas! |
| Flat Pygame 2D polygons looked basic compared to the 3D arena | **Pre-rendered 1280×720 HD GPU Arena Plates** baked directly from our ModernGL 3D Stadium (3D crowd bowls with 3-frame cheering animation, spotlights, rafter banners, LED ribbons, textured mat, pleated apron, steel steps, announce desk) |
| Paired moves (lock-ups, suplexes, pins) looked disconnected or clipped | **Authored 2D Socket Tracks + Foreground Arm-Wrap Layer** locking Attacker & Victim together pixel-for-pixel on every frame |

---

## 2. Visual & Rendering Architecture (`src/arcade2d/renderer2d.py`)

Everything renders at **native 1280×720 HD (60 FPS locked)** in 5 clean depth layers:

### Layer 0 — Pre-Rendered 3D-Lit HD Stadium Plates (`build/arcade2d/arenas/`)
Baked offline from our own ModernGL `WrestlingRenderer` (`render3d/arena.py` + `render3d/renderer.py`) using a **straight-on WWF WrestleFest broadcast camera** (`azimuth = -90°`, `elevation = 24°`):
- **6 Promotion Themes:** `CLASSIC WWF`, `WCW NITRO`, `NWO SOULED OUT`, `ECW ARENA`, `TNA IMPACT`, `AEW DYNAMITE`.
- **Animated 3D Stadium Crowd (3 Baked Frames per Theme):** Idle seated crowd, mid-cheer leaning/arms-up crowd, and high-pop standing roar — swapped dynamically with crowd excitement + live camera flashbulbs and volumetric overhead spotlight sweeps!
- **Exact Ring Geometry Contract (`arena_spec.json`):** The baker exports the **exact projected 2D pixel coordinates** of all 4 mat corners, rope heights (`bot/mid/top`), corner post bases, apron bounds, ringside floor bounds, and barricade walls. **Physics and visuals share the exact same coordinates to 0.0 px error — wrestlers can NEVER extend past the ropes.**

### Layer 1 — Dynamic 2D Spring-Physics Ropes (Back & Side)
- Rendered in real time as thick, anti-aliased, 3D-shaded cables anchored to the exact corner post coordinates from `arena_spec.json`.
- Real spring-damper physics: ropes visibly bow and vibrate when a wrestler leans on them, rebounds off an Irish Whip, or gets launched over the top rope in a Royal Rumble.

### Layer 2 — Depth-Sorted HD 2D Wrestlers, Referee, Weapons & Tables
- **Single-File Packed Atlas per Wrestler** (`build/arcade2d/fighters/<id>_atlas.png` + `meta.json`):
  - Native arcade height: **`~210–230 px`** (scaled subtly by perspective `Y` depth from `0.88×` at top rope to `1.08×` at front rope).
  - **Smooth anti-aliased cel/arcade shading** + crisp 2px dark ink outline + grounded soft elliptical mat shadow + subtle arena spotlight rim tint.
  - Loads in **<0.15s per wrestler** (zero startup freeze, zero `Not Responding`).
- **Paired Move Socket Locking + Foreground Arm-Wrap:**
  - During lock-ups, throws, submissions, and perpendicular pins, Attacker and Victim are positioned via frame-accurate `(dx, dy, dz, angle, layer_order)` socket tracks so hands, shoulders, and bodies physically connect on every frame.
  - **2-Layer Lock-Up & Suplex Interlocking:** Renders Victim's body sandwiched between Attacker's back arm and Attacker's foreground wrap arm (authentic *WWF WrestleFest* technique!).

### Layer 3 — Foreground Ropes, Front Turnbuckle Posts & Specialty Structures
- Crisp anti-aliased front ropes & metallic corner posts drawn cleanly in front of wrestlers.
- **Steel Cage & Hell in a Cell:** Pre-rendered 3D-lit back cage wall (Layer 0.5) + translucent camera-friendly front steel mesh (Layer 3.5) with climbable wall zones!
- **Tables, Chairs & Ringside Steps:** Depth-sorted 2D HD props with break-through splinter animations.

### Layer 4 — Arcade Juice, Dynamic Camera & Broadcast HUD
- **Dynamic WrestleFest Camera:** Smoothly tracks the midpoint of the action, zooms in (`1.0× -> 1.18×`) on finishers, pins, and big slams, and applies crisp hit-stop (`3–6 frames`) + directional camera shake on heavy impacts.
- **Impact FX:** Crisp multi-frame arcade hit sparks, shockwave rings, mat dust bursts, sweat droplets, dizzy stars, and bold floating arcade move callouts (`ATOMIC LEG DROP!!`, `REVERSED!!`, `TWO!!`).
- **Broadcast HUD:** Clean WrestleFest-inspired top nameplates with HD wrestler portraits, Health/Damage + Special/Spirit bars, match clock, Act badge, pin kick-out meter, submission rope-crawl indicator, and commentary ticker.

---

## 3. High-Fluidity 2D Sprite & Animation Pipeline (`tools/bake_arcade2d.py`)

Because Pure 2D only bakes **1 facing (Right, flipped cleanly for Left)**, we can bake **3× smoother animations** than 8-dir Hybrid while keeping atlases small and fast:

### Per-Wrestler Animation Spec (~350–400 smooth frames per legend in 1 compact atlas)
| Category | Clips | Frames / Clip | Playback Feel |
| :--- | :--- | :---: | :--- |
| **Locomotion & Stance** | `idle`, `walk`, `run`, `turn_pivot`, `rope_brace` | **12–16** | Distance-locked stride (0 foot-slide), rhythmic arcade bounce |
| **Standing Strikes** | `jab`, `straight_punch`, `right_hook`, `backhand_chop`, `forearm_smash`, `uppercut`, `front_kick`, `low_kick`, `big_boot`, `superkick` | **8–10** | Crisp 2-frame windup -> snappy impact hold -> clean retract |
| **Running & Rebound Strikes** | `running_lariat`, `running_big_boot`, `dropkick` (with back-bump + kip-up!), `running_spear`, `flying_forearm` | **12** | Explosive forward momentum + airborne hang + landing |
| **Ground & Top-Rope** | `stomp`, `elbow_drop`, `leg_drop`, `knee_drop`, `fist_drop`, `top_rope_climb`, `top_rope_taunt`, `dive_splash`, `dive_elbow`, `dive_crossbody` | **8–12** | Authentic turnbuckle climb, hang time & mat bounce |
| **Defense & Selling** | `block`, `hit_head`, `hit_body`, `dizzy`, `fall`, `down_faceup`, `down_facedown`, `getup` | **6–10** | Snappy knockback, mat bounce, fatigue-scaled get-up |
| **Paired Attacker / Victim** | `tie_loop`, `whip_pull`, `whip_hurl`, `bodyslam_atk/vic`, `suplex_atk/vic`, `powerbomb_atk/vic`, `ddt_atk/vic`, `piledriver_atk/vic`, `chokeslam_atk/vic`, `hiptoss_atk/vic`, `backbreaker_atk/vic`, `pin_perp_atk/vic`, `pullup_atk/vic` | **10–14** | Full smooth lift -> apex -> slam arcs with socket locking |
| **Submissions** | `sub_sharpshooter_atk/vic`, `sub_figure4_atk/vic`, `sub_crab_atk/vic`, `sub_sleeper_atk/vic` | **6** | Struggling loop + rope-crawl pull |
| **Showmanship & Cage** | `taunt`, `celebrate`, `cage_climb`, `cage_top`, `rumble_tumble` | **8–10** | Iconic poses & full over-the-top-rope tumble |
| **Referee (12 States)** | `idle`, `walk`, `run`, `kneel`, `slap_down` (10f!), `slap_up`, `sub_check`, `count_out`, `rope_break`, `bell`, `victory`, `hit` | **6–10** | Crisp drop-to-mat 1-2-3 slap synced with audio |

---

## 4. Arcade-Quality Gameplay & Combat Engine (`src/arcade2d/sim2d.py`)

Built clean, deterministic (fixed 60 Hz tick), and **100% pygame-free in the simulation layer** (carrying forward our proven `ratings.py`, `movesets.py`, `difficulty3d.py`, `federation3d.py`, `title_ladder3d.py`, and `sfx.py`):

1. **Tight Arcade Movement & Collision:**
   - Instant, responsive 4-way movement (`walk_x = 225 px/s`, `walk_y = 140 px/s`) with snappy 2-frame turnaround pivots — zero sluggish inertia.
   - Strict pixel-exact ring containment (`arena_spec.json` bounds) with crisp solid body separation (no walking through opponents, no extending past ropes).
   - Clean ringside entry/exit (`E` near ropes) with rope-parting animation.
2. **Crisp WrestleFest Striking & Hit-Confirm Combos:**
   - **A (Light Strike):** Fast jab / chop / forearm (`3-hit combo` -> stagger/knockdown).
   - **B (Heavy Strike):** Big Boot / Superkick / Hook / Forearm Smash (heavy knockback + 5-frame hit-stop).
   - **Directional Strikes (`Toward / Away / Up-Down + A/B`):** Driven by our 5-archetype `movesets.py`!
   - **Block / Reversal (`Shift / LB`):** Timed block right before impact triggers a crisp **PARRY / COUNTER** window!
3. **Signature Grapple, Lock-Up & Escalation System:**
   - Press **X** (or walk chest-to-chest) to snap into a **Collar-and-Elbow Lock-Up** with a responsive **WrestleFest Mash / Timing Surge Bar**.
   - Winner chooses: **A** (Light Throw: Arm Drag / Hip Toss / Snapmare), **B** (Medium Throw: Body Slam / Vertical Suplex / Backbreaker), **X** (Heavy Throw: Powerbomb / DDT / Chokeslam / Piledriver), **Y** (Irish Whip into ropes!), or **Finisher (`Space / RB`)** when Special meter hits 100%!
   - **Pacing & Reversals:** Trying Heavy moves on a fresh opponent carries a realistic reversal risk (scaled by `TEC` rating & `difficulty3d`); working them down unlocks big slams and finishers naturally.
4. **Rope Running, Irish Whip & Rebound Counters:**
   - Press **Y** to sprint to the ropes -> crisp `rope_brace` cable bend -> explosive `rope_rebound` -> **A** (Clothesline), **B** (Dropkick / Big Boot), **X** (Spear / Powerslam).
   - Whip an opponent into the ropes -> press **B** as they rebound for the **Airborne Two-Boot Dropkick** (with back-bump + kip-up recovery!), **A** for a **Big Clothesline**, or **X** for a **Back Body Drop / Spinebuster**!
5. **Downed Opponent, Perpendicular Pins, Submissions & Top Rope:**
   - Over downed foe: **A** (Pull Up into Lock-Up), **B** (Stomp / Knee Drop), **Y** (Elbow Drop / Leg Drop / Fist Drop), **X** (Perpendicular Pinfall Cover with sweeping kick-out needle!), **Up + X** (Submission Hold with rope-crawl escape!).
   - Near any corner: **Y** climbs the turnbuckle -> **A/B** launches archetype diving attacks (Flying Elbow, Big Splash, Crossbody).
6. **All 8 Match Modes & Full Roster:**
   - **Regular Singles, Steel Cage, Hell in a Cell, Tag Team (2v2 with hot tags & apron saves), Last Man Standing (10-count), Tables, Falls Count Anywhere, and 20-Man Royal Rumble** (with true over-the-top-rope parabolic eliminations onto the ringside floor!).
   - Full integration with **Title Ladder**, **Federation Mode (12-Month Calendar, Rivalries, Titles, Claude Booker)**, **0–99 Ratings**, **4 Difficulty Levels**, and **WrestleFest Audio (`sfx.py`)**.

---

## 5. Phased Implementation Roadmap (No Shortcuts)

### Phase 1 — Pre-Rendered 3D-Lit HD Arena Plates & Geometry Contract (~2–3 hrs)
- Build `tools/bake_arcade2d_arenas.py` to render all **6 promotion stadiums** (`WWF`, `WCW`, `nWo`, `ECW`, `TNA`, `AEW`) at native `1280×720` from `WrestlingRenderer` (each with **3 animated crowd-cheer frames** + Steel Cage / HIAC back & front overlays) and export `arena_spec.json` with exact pixel-aligned mat/rope/post/apron coordinates.
- **Gate 1:** Visually inspect all 6 baked arena plates + verify zero-error mat/rope alignment.

### Phase 2 — High-Fluidity 12–16 Frame 2D Sprite Baker & Socket Library (~3–4 hrs)
- Build `tools/bake_arcade2d_fighters.py` to bake **single-facing 12–16 frame smooth clips** (with foreground arm-wrap layer for lock-ups/throws) directly into 1 compact atlas per wrestler (`build/arcade2d/fighters/<id>_atlas.png`).
- Start with **Hogan, Vader, Bret Hart, Shawn Michaels, and Referee** to verify all 5 archetypes + Referee.
- **Gate 2:** Visual contact sheet of all core moves (walk, run, 3-hit combo, big boot, dropkick, lock-up, bodyslam, suplex, powerbomb, DDT, piledriver, sharpshooter, perpendicular pin + ref slap, over-the-top tumble) + verify `<0.15s` load time per wrestler.

### Phase 3 — Core Pure 2D Arcade Engine (`src/arcade2d/`) (~4–6 hrs)
- Build clean modular architecture:
  - `src/arcade2d/sim2d.py` — Fixed 60 Hz deterministic WrestleFest combat, movement, collision, lock-ups, paired-move socket tracks, rope rebounds, pins, submissions, top-rope, and AI.
  - `src/arcade2d/renderer2d.py` — 5-layer 1280×720 HD renderer (animated 3D stadium plates, live spring-physics ropes, depth-sorted fighters + arm-wraps, contact shadows, hit-stop, dynamic zoom camera, sparks/dust, broadcast HUD).
  - `src/arcade2d/referee2d.py` — Smart arcade referee (stays clear of action, slides in on pins, 10-frame mat slap synced to `1-2-3` audio/HUD, submission check, count-outs).
- **Gate 3:** Automated combat, rope-containment, paired-move alignment, and 60 FPS performance gates + live playable 5-legend vertical slice for Dan to playtest and tune feel before scaling!

### Phase 4 — Batch-Bake All 28 Legends + Wire All 8 Match Modes (~2–3 hrs)
- Batch-bake all **28 legends** (~8 minutes total on RTX 5060).
- Wire **Tag Team (2v2)**, **Steel Cage**, **Hell in a Cell**, **Tables**, **Last Man Standing**, **Falls Count Anywhere**, and **20-Man Royal Rumble** (true over-the-top-rope tosses onto ringside floor).
- **Gate 4:** Automated verification across all 28 legends & all 8 match modes.

### Phase 5 — Full Menus, Federation Mode, Title Ladder & Standalone `.exe` Release (~2–3 hrs)
- Connect our mouse-first desktop menus, **WWF Title Ladder**, and **Federation Mode (12-Month Calendar, Rivalries, Titles, Claude Booker)** cleanly to the Pure 2D HD engine.
- Package as a fast, lean standalone executable (`EmpireSportsWrestling2D.exe`) and install to Desktop.
- **Gate 5:** Full end-to-end smoke test of the packaged `.exe` (startup, menus, Exhibition, Rumble, Tag, Cage, Federation save/reload).
