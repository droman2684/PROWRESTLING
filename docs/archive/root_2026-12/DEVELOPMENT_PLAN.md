# Front Page Sports: Pro Wrestling — Animation & Playability Roadmap

This roadmap moves the prototype from AI-sliced concept sheets to a **fluid, arcade-tight 60 FPS pro wrestling engine** inspired by **Fire Pro Wrestling**, **WWF WrestleFest**, **WWF Royal Rumble (Genesis)**, and the procedural sprite-kit architecture of `E:\FrontPageSportsFootballPro`.

---

## Phase 1: Clean Sprite Pipeline & Animation Architecture (Eliminate Jitter & Artifacts)
**Goal:** Replace loose AI-generated grids with a deterministic, artifact-free, foot-anchored animation pipeline that scales to any roster size.

1. **Task 1.1 — Unified Procedural / Rigged Sprite Pipeline (Port `figure3d.py` + Cel/Fire Pro Shader):**
   - Port and adapt the sphere-chain / rigged 2.5D skeleton from `E:\FrontPageSportsFootballPro\game\src\render\figure3d.py` (or a modular 2D limb-rigged Fire Pro body-part system: head, torso, upper/lower arms, thighs, calves, boots).
   - **Why this is the single biggest animation upgrade:** Every wrestler automatically gets **60 FPS interpolated frames**, **zero chroma-key noise**, **100% consistent proportions**, **8/16 smooth facings**, and **recolourable gear/skin/hair** — AND every grapple move (Body Slam, Suplex, Back Drop, Piledriver, Sharpshooter, Leg Drop) works seamlessly between **any two wrestlers on the roster** without hand-generating `N × N` paired sheets!
2. **Task 1.2 — Frame Metadata & Anchor Manifest (`anim_manifest.json`):**
   - Store per-frame `(foot_x, foot_y)`, active hitbox rects, hurtbox rects, and **grapple attach sockets** (hand grip, waist lock, shoulder hoist, mat contact) in data rather than hardcoded timers.
3. **Task 1.3 — True 8-Frame Walk / Run & Anticipation-Impact-Recovery Curves:**
   - Give every strike and grapple 3 clear phases: **Startup (telegraph)** → **Active (hit/grab window + hit-stop)** → **Recovery (punishable whiff)**.
   - Add directional **turn-around** and **skid-stop** frames when reversing direction mid-sprint.

---

## Phase 2: Tight Grapple, Counter & Reversal System (Fire Pro / AKI Feel)
**Goal:** Make grappling feel responsive, strategic, and deeply rewarding instead of purely frantic mashing.

1. **Task 2.1 — Two-Tier Grapple Options (Timing + Mashing Hybrid):**
   - Keep classic **Mash Tug-of-War** as an arcade mode option, and add a **Fire Pro Timing Lock-Up** option (press your move right as shoulders lock for clean execution, or mash out of a losing clinch).
2. **Task 2.2 — Directional Grapple Moveset (Weak / Medium / Heavy):**
   - Expand `A`/`B`/`X`/`Y` inside grapple with **Left Stick direction** (Neutral vs. Up/Down/Toward) so each wrestler has 8–12 moves (e.g., Bret's **Russian Leg Sweep**, **Backbreaker**, **Sharpshooter**; Hogan's **Big Boot + Leg Drop**; Warrior's **Gorilla Press Slam**; Flair's **Knife-Edge Chop + Figure-Four**; Sting's **Stinger Splash + Scorpion Death Drop**).
3. **Task 2.3 — Strike & Grapple Reversals / Counters:**
   - Well-timed `X` or `B` during an incoming running attack triggers a **Hip Toss / Arm Drag / Back Body Drop counter** (classic WrestleFest / Royal Rumble highlight!).
   - Allow **Irish Whip Reversals** when both players press `Y` at the right moment.
4. **Task 2.4 — Synchronized Paired Move Timeline Engine:**
   - Replace hardcoded `if p < 0.36` blocks with a data-driven keyframe sequencer (`moves.json`) driving both attacker & victim `(x, y, z, pose, angle, camera_shake, sfx, damage, stamina)` in lockstep.

---

## Phase 3: Ring Physics, Ropes, Corners & Ringside Playability
**Goal:** Make the entire ring — ropes, turnbuckles, apron, and ringside floor/announce table — interactive.

1. **Task 3.1 — Full Rope Rebound & Corner Mechanics:**
   - Running into a turnbuckle climbs/bounces cleanly; whipping an opponent into a **corner turnbuckle** stuns them upright for a **Corner Splash / 10-Punch Mount / Superplex**.
   - Add **Top-Rope Diving Attacks** (Elbow Drop, Crossbody, Missile Dropkick) by walking to a corner and pressing `Y` to climb.
2. **Task 3.2 — Ringside Brawl & Announce Table Interactions:**
   - Allow exiting/entering the ring (roll under bottom rope or climb apron) to fight on the **padded ringside mats**.
   - Implement a **10-count ring-out timer** and an **interactive Announce Table** (clear the monitors → slam/suplex opponent *through* the announce table with breakable debris particles + huge crowd pop!).
3. **Task 3.3 — Dynamic Camera Framing:**
   - Subtle smooth camera pan & slight zoom-in during grapples, pinfalls, and finishers, plus directional screen shake tied to impact velocity.

---

## Phase 4: Match Flow, Pacing, Stamina & Signature Finishers
**Goal:** Give every match dramatic back-and-forth momentum (early feel-out → mid-match wear-down → heated comeback → finisher!).

1. **Task 4.1 — Momentum / Spirit & Stamina System:**
   - Track **Stamina** (drains when sprinting/mashing nonstop; brief breathers recover it) and **Momentum / Heat** (builds from landing combos, taunts, and big slams).
   - High momentum unlocks each wrestler's **Signature Finisher** (`A + B` or `LB + RB` when glowing!):
     - Bret Hart: **Sharpshooter** (submission mash battle!)
     - Owen Hart: **Spinning Enzuigiri / Sharpshooter**
     - Hulk Hogan: **Hulk Up + Leg Drop**
     - Ultimate Warrior: **Gorilla Press + Running Splash**
     - Ric Flair: **Figure-Four Leglock**
     - Sting: **Scorpion Death Drop / Scorpion Deathlock**
2. **Task 4.2 — Referee Entity & Near-Fall Drama:**
   - Add a crisp Y-sorted **Referee** who circles the action, slides into position on a pinfall cover, and slaps the mat for **1… 2… 2.9 kick-out!**
   - Add **Rope Breaks** when a pinned or submitted wrestler's foot/hand reaches the ropes.
3. **Task 4.3 — Adaptive Arcade AI Personalities:**
   - Give each wrestler distinct AI tendencies (Bret targets legs & chains grapples; Hogan brawls & Hulks up at low health; Warrior sprints & spams power moves; Flair chops, begs off, and hunts the Figure-Four; Sting hits high-impact splashes).

---

## Phase 5: Audio, Polish & Game Modes
**Goal:** Make every punch, chop, slam, and 3-count feel electric.

1. **Task 5.1 — Layered Crowd & Impact Audio:**
   - Dynamic crowd ambience that swells on big slams, near-falls (`"OOOOH!"` on a 2.9 kick-out), Flair chops (`"WOOO!"`), and finishers, plus distinct mat-slap, boot-thud, and table-crash SFX.
2. **Task 5.2 — Clean Broadcast Presentation & Modes:**
   - Minimal, toggleable match clock & subtle momentum indicator (keeping the ring clean), **Tag Team (2v2)** and **Royal Rumble / Gauntlet** modes, and custom match rules (Pinfall, Submission, Count-Out, No DQ).
