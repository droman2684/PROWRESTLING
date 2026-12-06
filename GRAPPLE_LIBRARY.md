# 3D Paired Grapple & Submission Library (17 Paired Animations)

All paired grapples, submissions, and the upgraded lock-up live in [`src/render3d/grapple_library.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/grapple_library.py) and can be interactively inspected frame-by-frame in [`src/grappling_lab.py`](file:///D:/FrontPageSportsProWrestling/src/grappling_lab.py) ([`launch_grappling_lab.bat`](file:///D:/FrontPageSportsProWrestling/launch_grappling_lab.bat)).

---

## 1. Twelve Biomechanical Paired Grapple Throws

| # | Move ID | Display Name | Category | Tier | Duration | Damage | Impact SFX | Primary Surface Grips | Key Biomechanical Silhouette |
|---:|---|---|---|---|---:|---:|---|---|---|
| 1 | `body_slam` | Body Slam | Slam | Weak | 1.45s | 7.5 | `slam` | `collar → cradle` | Deep squat scoop → horizontal chest carry → 90° turn → clean flat-back slam |
| 2 | `vertical_suplex` | Vertical Suplex | Suplex | Medium | 1.80s | 9.5 | `slam_heavy` | `facelock` | Planted bent setup → hip-load squat → delayed vertical inverted hang → side-by-side backward fall |
| 3 | `ddt` | DDT | Driver | Medium | 1.25s | 9.2 | `slam_heavy` | `ddt_lock` | Planted front facelock → wrench → explosive backward drop spiking victim face-first beside hip |
| 4 | `powerbomb` | Powerbomb | Slam | Strong | 1.65s | 11.5 | `slam_finisher` | `waist → powerbomb_lift` | Deep bent waistlock → upright shoulder stack pause → thunderous forward flat-back slam |
| 5 | `piledriver` | Piledriver | Driver | Strong | 1.65s | 11.8 | `slam_finisher` | `waist → piledriver_lock` | Inverted waistlock hoist → poised suspension → seated thigh-pocket spike → forward topple |
| 6 | `german_suplex` | German Suplex | Suplex | Strong | 1.45s | 10.5 | `slam_heavy` | `rear_waist` | Rear waistlock → deep hip squat → arching overhead bridge launch → flat-back release |
| 7 | `backbreaker` | Backbreaker | Breaker | Strong | 1.45s | 9.8 | `slam_heavy` | `collar → cradle` | Horizontal scoop carry → drop to one knee driving lumbar spine across raised thigh → mat roll |
| 8 | `hip_toss` | Hip Toss | Throw | Medium | 1.15s | 6.8 | `slam` | `wrist` | Side hip entry → rotational fulcrum flip (`0° → 156° → 270°`) → flat-back bump |
| 9 | `snapmare` | Snapmare | Throw | Weak | 1.00s | 5.5 | `mat` | `ddt_lock` | Front headlock over shoulder → kneeling forward roll into stunned seated posture |
| 10 | `arm_drag` | Arm Drag | Throw | Weak | 0.95s | 5.8 | `mat` | `wrist` | Fast wrist-and-shoulder pivot drop whipping victim overhead onto back |
| 11 | `spinebuster` | Spinebuster | Slam | Strong | 1.35s | 10.2 | `slam_heavy` | `waist` | Explosive double-leg waist scoop → 90° pivot turn → heavy kneeling flat-back slam |
| 12 | `chokeslam` | Chokeslam | Slam | Strong | 1.55s | 11.0 | `slam_finisher` | `throat` | Throat lock → towering vertical hoist with victim flailing → thunderous downward slam |

---

## 2. Four Live 3D Submission Holds & Upgraded Lock-Up

| # | ID | Display Name | Surface Grip IK | Biomechanical Mechanics |
|---:|---|---|---|---|
| 13 | `sharpshooter` | Sharpshooter | `ankles` | Victim prone with crossed bent legs; attacker straddles wide (`18 in`), sits back cranking rhythmic spine torque |
| 14 | `sleeper_hold` | Sleeper Hold | `sleeper` | Victim seated slumping & pawing at arm; attacker on one knee behind with right forearm across throat & left hand locking behind head |
| 15 | `boston_crab` | Boston Crab | `ankles` | Victim prone with legs bent high behind back; attacker stands behind leaning back pulling both ankles |
| 16 | `figure_four` | Figure-Four Leglock | `figure_four` | Victim supine with crossed legs; attacker seated past victim's feet facing victim, leaning back torqueing shins |
| 17 | `lockup` | Collar-and-Elbow Lock-Up | `collar` (mutual) | Height-adaptive gap (`25.5 in * sc_pair`), staggered athletic stances, left hand behind neck & right hand on opponent's elbow with downward elbow poles, dynamic circling & tug-of-war lean |
