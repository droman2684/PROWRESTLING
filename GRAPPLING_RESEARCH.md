# Pro-Wrestling Grappling Biomechanics & Two-Character Synchronization Research

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Scope:** Research foundation for redesigning live 3D paired grappling, throws, slams, suplexes, lock-ups, and submissions on the 24-bone Mixamo `.npz` rig pipeline (`hogan`, `bret`, `owen`, `warrior`, `perfect`, `dibiase`).

---

## 1. The Core Challenge: Cooperative Two-Character Kinematics

Unlike strikes (where two characters act mostly independently except at contact), professional wrestling grappling is **continuous cooperative two-body kinematics**:
- Both skeletons must stay geometrically coupled from lock-up through setup, weight-bearing lift, apex/suspension, rotation/drive, canvas impact, bounce, and sell.
- When heights vary (`owen` 70 in vs. `hogan` 79 in), rigid pre-baked animations fail immediately: hands float off collars/waists, shoulders clip through ribcages, or the victim's back hovers above or sinks beneath the mat.

---

## 2. Reference-Game Architecture Analysis

| Reference Franchise | Core Grappling Technique | Why It Feels Convincing & Impactful | Lessons Adopted Here |
|---|---|---|---|
| **WWF No Mercy / VPW2** (AKI) | Shared-origin paired keyframes with snap-alignment & delayed victim mass reaction | Unmatched *weight illusion*: brief squat before lift, deliberate suspension pause at apex, explosive downward drive, crisp mat-slap sound + brief hit-stop | Shared attacker-root frame, deliberate anticipation squat, dramatic apex hold (delayed vertical suplex, powerbomb stack), crisp impact acceleration curve |
| **Fire Pro Wrestling World** | Multi-stage cooperative beats (lock-up → scoop/cradle → quarter-turn carry → slam → pause → reset) | Strong storytelling silhouettes: every move reads clearly from broadcast 3/4 camera at 1-frame glance | Distinct silhouette stages per move, quarter-turn scoop carry on body slam, clear mat-bounce & breathing sell post-impact |
| **WWE 2K Series** | Dual-actor motion capture + collar-and-elbow normalization buffer + runtime Surface-Socket 2-Bone IK | Eliminates floating hands & clipping across 5'8"–7'0" body mismatches | Real-time **Dual-Character Surface-Socket IK** passing exact world-space wrist targets + anatomical elbow pole vectors to `LiveRig._chain_ik()` |
| **WWE SmackDown! HCTP / Day of Reckoning / AEW Fight Forever** | Snappy arcade timing, punchy camera shake/zoom-kick on canvas impact, immediate knockback/bounce | High responsiveness without sluggish windups; heavy impacts feel thunderous | Frame-rate-independent phase pacing, impact camera shake + mat-dust micro-VFX + heavy slam audio synchronized to exact `p = 1.0` canvas hit |

---

## 3. Biomechanical Principles of Fundamental Pro-Wrestling Grapples

Every believable grapple throw follows **7 coordinated biomechanical stages**:
1. **Tie-Up / Entry Setup**: Collar-and-elbow, front facelock, waistlock, or wrist control with grounded wide base.
2. **Load / Squat Anticipation**: Attacker drops center of mass (`com_dz < 0`), flexes knees (`85°–115°`), and pulls opponent's center of mass tight over the attacker's midfoot to minimize lumbar lever arm.
3. **Triple-Extension Lift & Counterbalance**: Ankles, knees, and hips extend explosively; torso shifts slightly rearward over the heels (`load` counterbalance) as opponent mass rises above hip height (`z > 40 in`).
4. **Carry / Apex Suspension**: Peak silhouette readability (horizontal cradle across chest, vertical inverted hang, seated powerbomb stack, or high hip-toss arc); opponent exhibits active core tension or subtle limb lag rather than frozen statue rigidity.
5. **Drive / Acceleration Arc**: High-speed rotational or downward drive (`ease="in"` / `"snap"`) pulling the victim's torso/shoulders cleanly onto the canvas.
6. **Canvas Impact & Anti-Penetration Grounding**: Exact mesh-aware vertical floor clamping ensures back/shoulder/face contact sits *flush* on `MAT_H` (zero hovering, zero sinking through canvas), coupled with synchronized mat-bounce (`p ∈ [1.0, 1.28]`), camera kick, and mat-dust VFX.
7. **Follow-Through & Controlled Separation**: Smooth grip release (`grip_weight: 1.0 → 0.0`, NEVER a 1-frame teleport!), attacker transitions cleanly back to athletic guard or kneeling/lying recovery while victim sells on the mat.

### Move-by-Move Biomechanical Profiles

1. **Collar-and-Elbow Lock-Up (`lockup`)**: Wide staggered athletic stance, foreheads/temples braced on opposite shoulders, left hand behind opponent's neck, right hand gripping opponent's left elbow/tricep with anatomical downward elbow poles (no arm corkscrewing), oscillating push/pull weight shifts.
2. **Body Slam / Scoop Slam (`BODY SLAM`)**: Deep knee squat hooking crotch/thigh (right arm) & collar/chest (left arm), triple-extension scoop rotating victim horizontally across chest (`z ≈ 54–58 in`), authoritative quarter-turn carry (`90°`), explosive forward-bending slam landing victim flat on upper back with arms spread for flat-back bump.
3. **Delayed Vertical Suplex (`VERTICAL SUPLEX`)**: Front facelock + waist/tights hook, knee dip loading hips under opponent's groin, explosive vertical hoist to full inverted handstand (`180°` pitch, `z ≈ 74–78 in`), dramatic suspension hold with subtle counter-arch, then synchronized backward fall onto upper backs (`-90°` attacker, `270°` victim).
4. **DDT (`DDT`)**: Tight front facelock trapping head under right armpit, brief chest-to-chest wrench, then sudden backward sit/fall (`arot: 0 → -90°`) while victim springs slightly off toes and spikes forehead/face-first (`vrot: +60° → +92°`) flush onto mat before collapsing prone.
5. **Powerbomb (`POWERBOMB`)**: Deep bent-over waistlock with victim's head tucked between attacker's thighs, explosive hip-drive hoist lifting victim upright onto shoulders/chest stack (`seated`, `z ≈ 68–74 in`), brief dramatic stall, then violent forward slam driving victim flat onto back (`-90°`) while attacker follows into a low power-squat.
6. **Piledriver (`PILEDRIVER`)**: Inverted waistlock scoop hoisting victim upside-down (`180°` pitch) tucked tightly against attacker's torso/thighs, brief poised hold, then explosive drop to seated/kneeling impact (`aground=True`) where victim's head stops safely in the thigh pocket while visually reading as a devastating spike, followed by victim toppling flat onto back.
7. **German Suplex (`GERMAN SUPLEX`)**: Rear waistlock (`yaw = 0°`), deep hip-load squat, explosive backward arch/bridge (`arot: -40° → -95°`) launching victim overhead in a tight tucked arc (`-150° → -205° → -270°`) onto upper shoulders/back.
8. **Backbreaker (`BACKBREAKER`)**: Scoop carry horizontally across chest (`-90°` pitch, `90°` yaw), followed by sudden drop onto one knee (`kneel`) driving victim's lumbar spine squarely across the attacker's raised thigh/knee, then rolling victim onto the mat.
9. **Hip Toss (`HIP TOSS`)**: Side-by-side hip entry (`turn`), loading opponent over the attacker's hip fulcrum, snapping torso rotation flipping victim cleanly over (`0° → 150° → 270°`) into a crisp flat-back bump.
10. **Snapmare (`SNAPMARE`)**: Front headlock over the shoulder, kneeling forward torque rolling victim cleanly over the shoulder (`40° → 140° → seated`) into a stunned sitting posture.
11. **Arm Drag (`ARM DRAG`)**: Fast wrist-and-shoulder leverage entry, pivoting hip drop whipping victim in a crisp high-arc flip onto their back.
12. **Spinebuster (`SPINEBUSTER`)**: Explosive double-leg waist scoop lifting victim vertically with a 90° pivot turn and driving them straight down flat onto their back while attacker drops into a heavy kneeling follow-through.
13. **Submission Holds (`SHARPSHOOTER`, `SLEEPER HOLD`, `BOSTON CRAB`, `FIGURE-FOUR`)**: Grounded dual-body holds with continuous IK hand locks onto victim's ankles/neck/legs, rhythmic torque-crank breathing cycles, and visible victim struggle/pain reactions.

---

## 4. Audit of Existing Grappling Pipeline Defects (`choreo.py` + `sim_bridge.py`)

Auditing `src/render3d/choreo.py`, `src/render3d/move_poses.py`, and `src/render3d/sim_bridge.py` exposed **5 concrete root causes**:
1. **Zero Hand/Foot IK Sent to `LiveRig`**: `sim_bridge.rig_pair_sprites()` passed `override={"joints": act.joints}` with `hands=None, feet=None`. Because Mixamo limbs are 15–25% shorter than `poses.py` stick figures, attacker hands routinely missed or clipped through the victim and attacker feet floated or slid.
2. **Scale-Blind Pairing**: `choreo.actors()` was invoked with empty `Look()` (scale `1.0`) instead of real rig heights (`owen` 70" vs `hogan` 79").
3. **Discontinuous Grip Snapping**: `choreo.py:181` used `grip = b.grip if k > 0.5 else a.grip`, teleporting attacker hands from collar to waist/cradle in 1 frame.
4. **Stick-Figure Floor Estimates vs. Skinned Mesh Bounds**: Hardcoded `_RAD` offsets did not match actual Mixamo mesh vertices, causing hovering or mat penetration at slam impact.
5. **Incomplete Live Submission & Lock-Up IK**: `_live_lockup` lacked explicit elbow pole hints, and only 2 of the 4 classic submissions (`Sharpshooter`, `Sleeper`) had dedicated live 3D handlers (`Boston Crab` and `Figure-Four` fell through to Sharpshooter).

---

## 5. Sources & References

1. AKI Corporation (*WWF No Mercy*, *Virtual Pro Wrestling 2*) — Master/slave root-aligned grapple synchronization and delayed mass-sell timing analysis.
2. *Fire Pro Wrestling World* (Spike Chunsoft) — Multi-beat cooperative throw silhouettes (scoop, quarter-turn carry, delayed suplex suspension, flat-back mat sell).
3. *WWE 2K* Series (Visual Concepts) — Collar-and-elbow normalization buffers and runtime two-bone IK surface locking across diverse character heights.
4. Pro-Wrestling Stunt Biomechanics — Triple-extension deadlift scoop mechanics, vertical suplex core-assisted suspension, DDT retrograde spike jump, powerbomb vertical torso stack, and piledriver thigh-pocket geometry.
