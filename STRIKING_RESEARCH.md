# Striking Mechanics & Biomechanical Animation Research (`STRIKING_RESEARCH.md`)

**Project:** Front Page Sports: Pro Wrestling (3D Live Presentation Engine)  
**Scope:** Fundamental punching, kicking, and pro-wrestling upper/lower-body striking mechanics, human biomechanics, skeletal animation architecture, and arcade wrestling presentation.

---

## 1. Human Biomechanics of Punching

Sports biomechanics studies (Vicon/3DMA motion capture, force-plate GRF analysis, and EMG sequencing) establish that an effective punch is **never an isolated arm movement**—it is a full-body proximal-to-distal kinetic chain initiated from the ground.

### 1.1 The Proximal-to-Distal Kinetic Chain
1. **Ground Reaction Force (GRF):** Rear-foot drive (plantarflexors + quadriceps) pushes obliquely backward/downward into the mat while the lead foot stabilizes and brakes forward momentum.
2. **Pelvis & Hip Rotation:** The rear heel pivots outward, unlocking the hip joint and accelerating the pelvis forward and around the vertical axis *before* the shoulders rotate.
3. **Hip–Shoulder Separation (X-Factor / Stretch-Shortening Cycle):** Because the pelvis rotates ahead of the ribcage (typically 12°–28° of axial separation during the transition from anticipation to execution), the obliques store elastic energy and then whip the thorax forward at peak angular velocity.
4. **Scapulohumeral Protraction & Shoulder Drive:** The striking shoulder protracts forward and slightly upward (protecting the chin) while the non-striking shoulder retracts symmetrically, amplifying chest rotation and maintaining guard.
5. **Coordinated Elbow Extension & Forearm Pronation:** The elbow drives along the punch line (never flaring prematurely on straight shots, rising to horizontal shoulder plane on hooks) and stops slightly short of anatomical lock (~162°–170° included angle) to prevent hyperextension while presenting a rigid wrist/knuckle structure.
6. **Non-Striking Hand (Guard Counterbalance):** The off-hand tucks cleanly to the jawline/temple (or counter-pulls subtly on wide power strikes) rather than floating or flailing outward.
7. **Head Stabilization:** The head remains centered over the base of support with the chin tucked and eyes locked on target—avoiding wild nodding or lunging past the lead knee.
8. **Proximal Deceleration & Distal Snap ("Effective Mass"):** Immediately prior to contact, the lower body and torso brake smoothly, transferring momentum into the distal fist and creating brief skeletal rigidity at impact before controlled retraction back to guard.

### 1.2 Distinct Punch Mechanics
- **Lead Jab (Quick):** Compact anticipation (subtle shoulder/pelvis coil ~6°–10°), short forward weight shift + lead-foot slide/step (3–5 in), straight elbow trajectory, minimal torso over-rotation (~14°–18°), rapid snap retraction straight back to guard.
- **Rear Straight / Cross (Standard):** Clear rear-leg load and weight transfer onto the lead leg (4–7 in COG advance), rear heel pivot, pronounced hip-before-shoulder torque (pelvis ~24°–32°, shoulders ~38°–48°), chin tucked behind lead shoulder, off-hand tight to jaw, controlled follow-through and recoil.
- **Hooks (Left/Right — Standard):** Weight shifts onto the opposite-side leg during wind-up, torso coils away (18°–26°), elbow elevates to roughly shoulder height (~80°–95° elbow bend maintained as a tight lever, never flailing straight), hips whip through first so the fist sweeps a compact horizontal arc across the target centerline and decelerates cleanly into follow-through rather than spinning out of control.
- **Uppercut (Heavy):** Level change via knee flexion (3–4 in pelvis dip) and subtle torso side-tilt toward the striking side, fist drops compactly to rib/hip level (not behind the back), then explosive leg extension + hip drive propels the forearm nearly vertically upward under the opponent's chin.
- **Wrestling Forearm Smash (Standard):** Signature pro-wrestling strike. Distinct from a boxer's hook or spinning elbow: the wrestler steps in with heavy forward weight transfer, coils the torso back with the elbow bent (~75°–95°) and fist tight near the chest/shoulder, then drives the **entire meaty outer forearm** forward and slightly upward into the opponent's jaw/collarbone with strong chest torque and follow-through across the centerline—big readable silhouette, heavy theatrical commitment.
- **Backhand Chop (Standard):** Pro-wrestling knife-edge chop: high wide wind-up across/outside the chest, open hand/blade leading, dramatic torso rotation and horizontal sweep across the opponent's chest with audible/visible snap and follow-through.
- **Body Punch (Standard):** Explicit vertical level change (knees flex 3–5 in, torso leans forward slightly), compact tight hook/shovel-hook trajectory targeting the solar plexus/ribs underneath a high guard.
- **Overhead Clubbing Strike / Double Axe Handle (Heavy):** Both hands clasp/cock overhead with slight back-extension anticipation, then legs and trunk crunch downward explosively to drive the forearms/fists down onto the opponent's shoulders/upper back.

---

## 2. Human Biomechanics of Kicking

Kicks shift the character from a bilateral stance to a **unilateral balance state**. Without coordinated Center of Mass (COM) transfer, support-foot stabilization, and upper-body counterbalance, 3D kicks immediately look like floating leg-flails.

### 2.1 Universal Kicking Principles
1. **Weight Shift onto Support Leg:** Before the kicking foot leaves the mat, the pelvis shifts laterally 2.5–4.5 inches over the support foot so the COM sits over the single base of support.
2. **Support Foot Anchoring & Pivot:**
   - **Linear Kicks (Front Kick, Big Boot, Knee Lift):** Support foot stays planted flat (or slight ball-of-foot load), providing a rigid vertical/horizontal anchor without sliding across the canvas.
   - **Rotational Kicks (Low Kick, Roundhouse, Side Kick, Superkick):** Support foot pivots outward (`35°–95°` depending on height/rotation) around the ball of the foot so the hip socket opens anatomically without twisting the support knee.
3. **Knee Chamber (Anticipation):** The kicking leg NEVER swings straight from the floor like a rigid pendulum (except deliberately stylized Big Boot rise, which still bends the knee through the initial lift). Proper kicks chamber the knee first—shortening the moment of inertia for snappy acceleration and telegraphing the kick cleanly.
4. **Upper-Body Counterbalance:** As the leg extends forward or laterally, the torso pitches backward (front/superkick) or leans laterally away from the kicking leg (roundhouse/side kick), while the arms counterbalance (guard hand up by jaw, kicking-side arm whipping downward/outward to oppose angular momentum).
5. **Re-Chamber & Controlled Plant (Recovery):** After contact/peak extension, the knee re-chambers (retracting the shin before dropping the foot) and the foot plants back into a balanced fighting stance—preventing the leg from dropping dead like a log or teleporting back.

### 2.2 Distinct Kick Mechanics
- **Front Kick to Midsection (Standard):** Support leg anchors slightly bent, COM shifts over left foot, right knee drives high forward (hip height, shin tucked), hips thrust forward while shoulders lean back ~12°–16°, foot snaps out sole/ball-first into midsection, brief extension hold, re-chamber, controlled plant.
- **Low Kick (Quick):** Crisp Muay Thai / strong-style thigh/calf kick. Minimal telegraph, quick lateral weight shift + slight drop in support knee, ~40°–55° support-foot pivot, knee swings forward-and-inward at thigh height (18–24 in above mat), shin/instep whips cleanly across the target thigh with downward-inward arc, fast retraction back to stance.
- **Side Kick (Standard):** Support foot pivots ~85°–100°, hips turn side-on, kicking knee chambers tightly across the front of the torso, heel drives linearly out laterally into chest/midsection while upper body counter-leans away, crisp re-chamber and pivot back.
- **Roundhouse Kick (Heavy):** Full hip turnover, support foot pivots ~80°–95°, torso counter-leans ~20°–26° laterally away, kicking knee sweeps around on a horizontal plane, shin whips through target ribs/head with pointed instep and follow-through arc before retracting.
- **Big Boot (Heavy):** Classic pro-wrestling heavyweight stopper. Heavy weight shift onto rear/support leg, torso leans back ~18°–22°, front/lead or rear leg drives high and straight upward-forward with flexed boot sole ("sole-first wall") at face height, strong hold at contact, heavy deliberate plant.
- **Superkick (Heavy):** Theatrical pro-wrestling side-thrust chin kick. Compact chamber + rapid 90° hip/support-foot pivot, torso leans dramatically away (~24°–30°), leg snaps steeply upward-sideways to chin height (58–66 in) with crisp sole/heel presentation, theatrical slap/arm-counterbalance silhouette, controlled re-chamber and stance recovery.
- **Knee Lift (Standard):** Close-range wrestling gut knee. Hands reach forward slightly as if framing/pulling shoulders while pelvis thrusts forward and bent knee (~115°–130° flexion, foot tucked beneath hip) drives sharply upward into opponent's midsection.
- **Standing Stomp (Contextual):** Positioned over grounded opponent. Weight transfers firmly to support leg, striking knee hoists high (~hip+ height) with slight backward lean anticipation, then hips drive straight down to slam the boot sole onto the downed torso/ribs before stepping smoothly back to stance.

---

## 3. Skeletal Animation & Technical Architecture Principles

1. **Hybrid Authored Keyframe + Procedural IK Architecture:**
   - Pure raw procedural formulas without phase-structured biomechanical poses produce robotic/stiff or flailing motion.
   - Pure unadapted mocap clips fail when facing arbitrary opponent distances, heights, or builds (cruiserweight vs. heavyweight).
   - **Best Practice (Hybrid):** Author clean, structured biomechanical phase curves (Stance → Anticipation/Load → Weight Transfer → Execution/Snap → Contact → Follow-Through → Retraction/Recovery → Stance) in normalized coordinates proportional to character rig metrics, then layer **constrained Two-Bone IK** with explicit anatomically valid **pole vectors**, **target clamping**, **joint angle limits**, **world-space support-foot locking**, and **crossfaded hand/foot transitions** so transitions never pop.
2. **Two-Bone IK & Pole Vector Discipline:**
   - Every elbow and knee IK solve MUST receive an explicit, continuous pole vector orthogonalized robustly against the root-to-target vector (never using `el - sh` when it becomes collinear with `hand - sh`!).
   - Reach must be soft-clamped (`<= 0.965 * (l1 + l2)` for punches, `<= 0.975 * (l1 + l2)` for full-extension kicks) so limbs never hyperextend or mathematically snap into singularity at 180°.
3. **Humeral / Femoral Roll Control:**
   - Simply applying shortest-arc `_rot_between(rest_y, dir)` from `Spine2` onto `LeftArm`/`RightArm` leaves upper-arm twist uncontrolled, which causes the child forearm hinge axis to rotate unpredictably and twist the wrist/elbow ("corkscrewing").
   - Aligning the upper-arm/thigh bone's hinge plane cleanly with the IK bend plane (`arm_dir` + `bend_normal`) guarantees elbows and knees bend strictly on their true anatomical hinge axis!
4. **Root Motion vs. In-Place & Ground Contact:**
   - Because gameplay spacing and pushboxes are owned by `MatchSimulation`, animations should express **local center-of-gravity shift and controlled step-in** inside figure space while locking the support foot cleanly to the mat plane (`z = floor_z`) rather than letting a global min-vertex grounding pass latch onto a swinging toe and float the wrestler.
5. **Non-Linear Easing Curves:**
   - Anticipation uses slow-out easing (building tension into a brief peak coil).
   - Execution uses explosive snap/quintic-out or steep S-curve acceleration (2–4 frames of rapid travel across the strike zone).
   - Contact holds briefly (1–2 visual frames + synchronized hit-stop on impact).
   - Follow-through decelerates smoothly (cubic-out) into controlled recovery (smoothstep) back to guard.

---

## 4. Pro Wrestling Game Reference Analysis

| Title | What Makes Striking Convincing & Impactful | Key Design Takeaways for FPS:PW |
|---|---|---|
| **WWF No Mercy / WrestleMania 2000 (AKI)** | Clear weighted anticipation before every blow; strong contrast between quick jabs/chops and committed heavy strikes; crisp 3–5 frame hit-stop on solid contact; directional head/gut sell animations matched to strike zone; grounded footwork. | Separate quick vs. standard vs. heavy silhouettes and recovery commitments; use subtle hit-stop (3–5 frames) ONLY at exact visual contact; sell light vs. heavy and head vs. body distinctly. |
| **WWE SmackDown! Here Comes the Pain** | Fast, snappy startup on light strikes; readable 3-hit combos flowing naturally left → right → power finish; strong reactionary staggers and spatial knockback that preserve ring rhythm. | Keep jabs/low kicks crisp (~20–27 frames at 60 FPS); make combo steps escalate visibly in torso torque, weight shift, and reaction power. |
| **WWE Day of Reckoning** | Tight spacing discipline, clear high/low/heavy readability, smooth transitions from strike recovery back into neutral stance or grapple lock-up without snapping. | Smooth crossfades on both torso AND IK hand/foot targets; reliable input buffering during late recovery. |
| **AEW Fight Forever** | Arcade responsiveness paired with expressive pro-wrestling strike poses (forearm smashes, chops, superkicks) that read clearly from an elevated broadcast camera. | Exaggerate silhouettes slightly (+10–15% clarity in torso twist, chamber height, and follow-through) so strikes read unmistakably from the elevated 3/4 camera. |
| **Fire Pro Wrestling World** | Unforgiving range honesty—strikes never connect from visibly outside reach; missed strikes visibly whiff and recover with punishable lag; authentic puroresu forearms, chops, and low kicks. | Synchronize hitboxes strictly to active limb extension windows and effective reach; whiffs complete full follow-through and recovery without teleporting. |
| **WWF WrestleFest** | Immediate readability, bold poses, chunky impact feedback (sound + hit-stop + subtle camera shake + crowd pop) that elevate clean animations. | Layer configurable hit-stop, subtle camera kick, and impact SFX strictly *on top of* already-believable biomechanical poses. |
| **WWE 2K Series** | Full-body kinetic chains where feet pivot, hips drive ahead of shoulders, off-hands guard or counterbalance, and opponent reactions recoil along the exact strike vector. | Drive every strike from the ground up (foot plant/pivot → hip turn → spine coil → shoulder/elbow/wrist or hip/knee/ankle). |

---

## 5. Sources & References

1. Biomechanics of Punching — Proximal-to-distal kinetic chain, ground reaction force, hip-shoulder separation, and effective mass:
   - Lenetsky, S. et al. / NIH PubMed Central — *Kinetic and Kinematic Factors in Punching* ([nih.gov](https://pubmed.ncbi.nlm.nih.gov/))
   - Filimonov, V.I. / DSHS Cologne — *Lower-Limb Drive and Trunk Rotation in Straight Punches* ([dshs-koeln.de](https://www.dshs-koeln.de/))
   - MDPI *Applied Sciences / Sports* — *Effective Mass and Impulse Transmission Across Straight vs. Hook Punches* ([mdpi.com](https://www.mdpi.com/))
2. Biomechanics of Kicking — Support-foot pivot, COM lateral transfer, hip turnover, and upper-body counterbalance:
   - NIH / PubMed Central — *3D Kinematics of Roundhouse and Front Kicks: Support Foot Pivot and Pelvis-Thorax Coordination* ([nih.gov](https://pubmed.ncbi.nlm.nih.gov/))
3. Technical Animation & Game Combat Systems:
   - Two-Bone Analytical IK, Pole Vectors, Joint Rotation Limits, Foot Locking, and Easing Curves in Real-Time Game Engines.
   - Comparative Combat Design & Timing Analyses of *WWF No Mercy*, *WWF WrestleMania 2000*, *WWE SmackDown! Here Comes the Pain*, *WWE Day of Reckoning*, *AEW Fight Forever*, *Fire Pro Wrestling World*, *WWF WrestleFest*, and the *WWE 2K* series.
