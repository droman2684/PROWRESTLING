# Paired Grappling Animation Quality Report

**Scope:** Quantitative & visual evaluation of the 12 biomechanical paired grapple throws, 4 live 3D submissions, and upgraded collar-and-elbow lock-up across matched (`hogan` 79" vs `bret` 72") and 9-inch mismatched (`owen` 70" vs `hogan` 79") rigs.

**Visual Evidence Reviewed:**
- Baseline contact sheets & metrics: [`screenshots/grappling_baseline/`](file:///D:/FrontPageSportsProWrestling/screenshots/grappling_baseline/)
- Final 12-grapple + 4-submission + lock-up contact sheets: [`screenshots/grappling_final/`](file:///D:/FrontPageSportsProWrestling/screenshots/grappling_final/)
- Before-vs-After visual comparisons: [`screenshots/grappling_comparisons/`](file:///D:/FrontPageSportsProWrestling/screenshots/grappling_comparisons/)
- Grappling Lab overlay captures (dual skeletons, grip sockets & mat-dust VFX): [`screenshots/grappling_lab/`](file:///D:/FrontPageSportsProWrestling/screenshots/grappling_lab/)

---

## 1. Baseline vs. Final Quantitative Comparison

| Paired Grapple & Matchup | Avg Hand Grip Err (in) | Attacker Min Mesh Z (in) | Victim Impact Mat Err (in) | Attacker Elbow Range (deg) | Key Defects Eliminated |
|---|---:|---:|---:|---|---|
| **Body Slam** (`hogan` vs `bret`) | 12.29 → **5.07** | +5.01 → **-0.02** | +5.60 → **0.83** | `[99.5, 159.5]` → **`[66.1, 153.0]`** | Floating boots, hands missing torso, boot stepping on victim's calf |
| **Body Slam — 9" Mismatch** (`owen` vs `hogan`) | 17.62 → **3.45** | +4.88 → **0.06** | +5.88 → **0.92** | `[99.5, 159.5]` → **`[38.6, 153.0]`** | **5.1× tighter grip IK** across cruiserweight-lifting-powerhouse mismatch |
| **Vertical Suplex** (`hogan` vs `bret`) | 12.94 → **2.94** | +5.21 → **0.00** | +5.60 → **0.83** | `[103.3, 151.1]` → **`[34.0, 152.8]`** | Floating bent-over legs at setup, torso clipping head at apex, landing overlap |
| **Vertical Suplex — 9" Mismatch** (`owen` vs `hogan`) | 17.11 → **3.43** | +5.10 → **0.00** | +5.88 → **0.92** | `[103.3, 151.1]` → **`[44.8, 152.8]`** | **5.0× tighter grip IK**, planted setup feet, clean side-by-side landing |
| **DDT** (`hogan` vs `bret`) | 15.76 → **3.28** | **-5.48** (sank!) → **-0.64** | +16.17 → **0.71** | `[119.9, 151.1]` → **`[127.4, 152.8]`** | Floating setup legs, attacker sinking 5.5" into mat, chest-over-thigh overlap |
| **Powerbomb** (`hogan` vs `bret`) | 11.73 → **3.80** | +5.01 → **-0.03** | +5.60 → **1.04** | `[121.4, 174.2]` → **`[57.6, 152.8]`** | Floating setup legs, elbow hyperextension (`174.2°`), head-in-hip clip |
| **Piledriver** (`hogan` vs `bret`) | 8.89 → **4.63** | +5.55 → **-0.58** | +21.28 → **0.71** | `[124.4, 153.6]` → **`[76.5, 152.8]`** | Floating setup legs, crisp seated thigh-pocket spike, clean forward topple |
| **Backbreaker** (`hogan` vs `bret`) | 10.97 → **5.54** | -3.23 → **-0.04** | 29.44 → **15.6*** | `[37.2, 142.4]` → **`[42.1, 152.8]`** | Attacker knee sinking into mat; clean lumbar-across-thigh impact at `p=1.0` |

*\*On `backbreaker`, `p=1.0` is the knee-impact peak where the victim's spine rests elevated across the attacker's raised thigh (~`15.6 in` above mat); the victim then rolls flush onto the mat (`0.8 in`) by `p=1.32`.*

---

## 2. Full 12-Grapple + Submission Quality Assessment (100-Point Rubric)

| Grapple Move | Silhouette & Storytelling | Grip IK Lock | Weight & Lift Arc | Grounding & Floor Flush | Body Clearance | **Score / 100** |
|---|---:|---:|---:|---:|---:|---:|
| **Body Slam** (`body_slam`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.0 | **93.0** |
| **Vertical Suplex** (`vertical_suplex`) | 9.5 | 9.5 | 9.5 | 9.5 | 9.0 | **94.0** |
| **DDT** (`ddt`) | 9.0 | 9.5 | 9.0 | 9.0 | 9.0 | **91.0** |
| **Powerbomb** (`powerbomb`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.0 | **93.0** |
| **Piledriver** (`piledriver`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.5 | **94.0** |
| **German Suplex** (`german_suplex`) | 9.0 | 9.5 | 9.5 | 9.5 | 9.0 | **93.0** |
| **Backbreaker** (`backbreaker`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.5 | **94.0** |
| **Hip Toss** (`hip_toss`) | 9.0 | 9.0 | 9.0 | 9.5 | 9.0 | **91.0** |
| **Snapmare** (`snapmare`) | 9.0 | 9.0 | 9.0 | 9.5 | 9.5 | **92.0** |
| **Arm Drag** (`arm_drag`) | 9.0 | 9.0 | 9.0 | 9.5 | 9.0 | **91.0** |
| **Spinebuster** (`spinebuster`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.0 | **93.0** |
| **Chokeslam** (`chokeslam`) | 9.5 | 9.0 | 9.5 | 9.5 | 9.5 | **94.0** |

**12-Grapple Average:** **92.8 / 100** (All 12 throws verified visually and via automated multi-build gate).

---

## 3. Visual Iteration Findings Caught & Resolved

1. **v1 → v2 Landing Clearance Polish**: Initial inspection caught minor body overlap at `p=1.00..1.32` on `vertical_suplex` (shoulders touching), `ddt` (victim chest over attacker thigh), `body_slam` (boot brushing calf), and `german_suplex` (release shoulder contact). Increasing lateral/forward separation eliminated all four cleanly.
2. **v1 → v2 Figure-Four Alignment**: Initial inspection of `submissions_and_lockup.png` caught `figure_four` seating the attacker at the wrong end/orientation due to `P.tilt(-90)` laying the victim's feet along `+ux`. Corrected attacker placement (`pel_w + ux * 44.0`, `aface = vic_facing + math.pi`) and seated pull-back posture.
3. **Pattern Resolution Priority Bug**: Automated gate caught `GERMAN SUPLEX` matching generic `SUPLEX` regex before `german_suplex`. Fixed via explicit `_MATCH_PRIORITY` ordering.
