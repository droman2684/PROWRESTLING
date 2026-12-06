# Independent Audit Prompt — 3D Wrestling Animation, Biomechanics & Move Set Review

> **How to use:** Point another AI coding/design agent at the `audit_package/` folder (or upload the files inside it) and paste everything below the divider line.

---

## Prompt to Copy & Paste

You are a **Principal Combat Animator, Technical Animator, and Pro Wrestling Game Systems Designer** (with deep expertise in *WWF No Mercy*, *WWE SmackDown! Here Comes the Pain*, *Fire Pro Wrestling World*, *AEW Fight Forever*, and *WWE 2K*).

Perform a **rigorous, brutally honest, actionable audit** of the 3D striking, grappling, submission, locomotion, and move-set systems in this `audit_package/` folder for **Front Page Sports: Pro Wrestling (3D)**.

### Context & Constraints You Must Respect
- **Engine**: Custom Python + ModernGL + Pygame 3D renderer with **24-bone Mixamo-rigged `.npz` characters** (`build/live/*.npz`, 8 live 3D legends: `hogan`, `bret`, `owen`, `perfect`, `warrior`, `dibiase`, `hbk`, `macho`).
- **Hands**: No individual finger bones — open hand vs. closed fist is controlled via a vertex-morph `fist` channel (`0.0` open, `1.0` closed).
- **Camera**: Isometric/orthographic broadcast view (wide full-ring default).
- **Known Limitations**: Read `docs/KNOWN_ISSUES.md` first so you do not waste time re-flagging already accepted trade-offs unless you have a materially better architectural fix.

---

### Files Included in This Package
- **`code/`**:
  - `strike_library.py` — 22 biomechanical strikes + 9 matched hit reactions
  - `grapple_library.py` — 12 paired grapple throws, 4 live 3D submissions, lock-up, Dual-Rig Surface-Socket Hand IK, skinned-mesh floor clamping
  - `live_rig.py` — 24-bone skeletal rig, constrained 2-bone IK, joint/speed limits, retargeting
  - `strikes.py` — per-legend strike kits, directional & running strike routing
  - `footwork.py` — stance grounding, walk/run cycles, pose crossfading
  - `style.py` — per-legend movement & posture personality parameters
  - `choreo.py` — specialty moves (finishers, corner moves, Irish whips, bridging pins)
  - `strike_combat.py` — strike state machine, input buffering, swept hit detection, guard-break, counter-hit
  - `sim_bridge.py` — bridges `MatchSimulation` states to live 3D poses
  - `prototype.py` — lock-up mash tug-of-war, damage-scaled grapple tables, running counters, corner moves, finishers
  - `roster.py` & `moves.py` — legend archetypes, signature finishers, underlying sim `MOVE_DEFS`
  - `striking_lab.py` & `grappling_lab.py` — interactive frame-by-frame inspection labs
- **`docs/`**: Architecture docs, move libraries, quality reports, and `KNOWN_ISSUES.md`
- **`tests/`**: Automated biomechanical verification gates (`test_striking_mechanics_gate.py`, `test_grappling_mechanics_gate.py`)
- **`metrics/`**: Quantitative frame-by-frame joint-angle, foot-slide, and floor-clearance JSON logs (`all18_metrics.json`, `grapple_metrics.json`)
- **`screenshots/`**: Representative multi-frame contact sheets for strikes, paired grapples, submissions, and `hbk_vs_macho_showcase.png`

---

### Required Audit Sections

Please inspect the code, metrics, tests, and screenshots thoroughly and deliver a structured review covering these **7 areas**:

#### 1. Striking Biomechanics & Feel (`strike_library.py`, `strikes.py`, `strike_combat.py`)
- Critique anticipation, weight transfer, torso twist, non-striking guard arm, follow-through, and recovery across the 22 strikes.
- Identify specific moves that still read as stiff, under-telegraphed, floaty, or mechanically weak from the orthographic broadcast angle.
- Review frame timings (startup / active / recovery), hit-stop, whiff penalties, combo flow, and cancel windows for arcade responsiveness vs. weight.
- Audit the 9 hit reactions (`evaluate_hit_reaction`) — do hits feel genuinely sold with believable recoil, staggered footing, and knockback?

#### 2. Paired Grappling, Submissions & Lock-Up (`grapple_library.py`, `choreo.py`, `sim_bridge.py`)
- Critique the 12 paired grapple throws (`body_slam`, `vertical_suplex`, `ddt`, `powerbomb`, `piledriver`, `german_suplex`, `backbreaker`, `hip_toss`, `snapmare`, `arm_drag`, `spinebuster`, `chokeslam`) and 4 submissions (`sharpshooter`, `sleeper_hold`, `boston_crab`, `figure_four`).
- Evaluate weight selling (lift dip/strain, apex stall/hang-time, impact snap, mat bounce, post-slam recovery, and attacker celebration/recoil).
- Audit the Dual-Rig Surface-Socket Hand IK and height-mismatch scaling (`owen` vs `hogan`) for clipping, wrist twist, or unnatural contact points.
- Identify where legacy `choreo.py` fallbacks (finishers like `ATOMIC LEG DROP`, `MACHO ELBOW DROP`, `GORILLA PRESS`, corner moves, Irish whips) lag behind the new `grapple_library.py` quality bar.

#### 3. Skeletal Rig, IK & Locomotion Blending (`live_rig.py`, `footwork.py`, `style.py`)
- Review 2-bone IK pole vectors, joint-angle clamping, `limit_speed()`, and foot-planting math for edge-case pops, knee flips, or foot skating.
- Critique transitions between idle ↔ walk ↔ run ↔ strike ↔ hit-react ↔ lock-up ↔ grapple ↔ ground ↔ getup. Where do poses snap or lose momentum?

#### 4. Legend Differentiation & Wrestling Identity (`style.py`, `strikes.py`, `prototype.py`, `roster.py`)
- Right now, lock-up grapple tables (`GRAPPLE_TABLE` / `TOWARD_TABLE` in `prototype.py`) are largely shared across all legends until 100% Special triggers a finisher.
- Propose concrete, high-impact ways to make **Hogan, Bret, Owen, Mr. Perfect, Ultimate Warrior, Ted DiBiase, Shawn Michaels, and Macho Man** feel unmistakably distinct in stance, strikes, signature grapples, taunts, and comeback sequences — without exploding authoring cost.

#### 5. Move Set Gaps & High-Value Additions
- Review what's currently in the game vs. what defines a classic 1980s/1990s Golden Era wrestling game.
- Recommend the **top 8–12 highest-impact missing moves** (e.g., signature moves, top-rope finishers like Macho Man's flying elbow, dirty heel moves like eye rake/low blow, Irish whip rebounds, back grapples, wake-up taunts, pin-breakup animations) and specify exactly where each fits in the existing input scheme (`A / B / X / Y / Toward + btn / Guard / Running / Corner / Ground`).

#### 6. Combat Depth & Match Pacing (`prototype.py`, `strike_combat.py`)
- Critique the lock-up mash system, damage phase progression (`<25% / 25–50% / 50%+`), reversal/parry risk-reward, stamina/fatigue, and pin/submission drama.
- Flag any dominant strategies, unresponsive dead zones, or repetitive loops in the current combat state machine.

#### 7. Prioritized Implementation Roadmap
- Rank every recommendation into **P0 (High-impact quick wins)**, **P1 (Major animation/move-set upgrades)**, and **P2 (Polish & stretch goals)**.
- For every single item, cite:
  - **Exact file(s) and function(s)** to modify
  - **Specific root cause or opportunity** (with line numbers or parameter values where relevant)
  - **Concrete technical design** (exact math, curve, keyframe phase, or state-machine change)
  - **How to verify it** (automated assertion or visual frame check in `striking_lab.py` / `grappling_lab.py`)

Be specific, technical, and opinionated — skip generic praise and focus on concrete upgrades that will make this feel like a **commercial-grade classic pro wrestling game**.
