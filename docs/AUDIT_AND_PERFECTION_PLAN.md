# Pure 2D HD WrestleFest — Full Audit & Perfection Plan

## Part 1: Full Animation, Move, Paired Move & Entrance Audit

| Area | Audited Gap | Perfection Fix |
|---|---|---|
| **Ring Entrances** | Entrances rendered on zoomed-in ring plate; wrestlers appeared near left apron instead of walking from backstage outside the ring. | Bake 6 dedicated 3D-lit **Backstage Entrance Ramp Plates** (`<theme>_entrance_0/1.png`) framed on the archway, carpeted aisle & cheering fans. Walk/sprint wrestlers down the backstage ramp (`0..5.6s`), then TV dip-cut into the giant WrestleFest ring for the signature center-ring pose (`5.6..9.15s`) and corner settle. |
| **Paired Throws (75 `MOVE_DEFS`)** | (1) Depth sort ignored `+1.0` tie-breaker when sorting by `sy_gnd`; (2) Rear moves (German Suplex, Back Drop, Full Nelson, Atomic Drop) inverted victim facing; (3) Victims could drift visually from attacker hands at lift apex. | Add explicit `sort_bias` to painter's sort (`+5.0` for lifted victims, `+8.0` for `pin_atk`, `+4.0` for `sub_atk`); fix rear-facing move set (`f_los = f_win`); socket-lock victim proximity during lifted/held phases (`z > 8` or `p < 0.72`). |
| **Submissions (4 families)** | Attacker/victim rendered at raw sim positions, leaving occasional hand/leg gaps. | Socket-lock attacker relative to victim per family (Sharpshooter/Crab at legs, Figure-Four interlocked in front, Sleeper/Cobra behind shoulders with same facing & `-2.0` depth bias). |
| **Perpendicular Pins** | Depth tie-breaker could flicker if `sy_gnd` matched. | Enforce `sort_bias = +8.0` on `pin_atk` over `pin_vic` and position Referee cleanly beside the cover for clear 10-frame mat slaps. |
| **Solo States & Rope Bounce** | `irish_whip`, `climb_ring`, `exit_ring` fell back to `idle`; `rope_brace` facing could look inward before rebound. | Map all remaining solo states (`irish_whip`, `climb_ring`, `exit_ring`, `finisher`) cleanly; face outward into ropes during `rope_brace` and snap inward on `rope_rebound`. |

## Part 2: Adding All 16 Uploaded Legends (28 -> 44 Total Legends!)
Using local orthographic UV-projection onto matched-build rigged `.npz` base meshes (`tools/import_apose_legend.py`, zero Meshy tokens!) followed by our native 420×420 sharp HD atlas baker (`tools/bake_arcade2d_fighters.py`):
1. `yokozuna` — **Yokozuna** (Banzai Drop, Superheavyweight)
2. `nash` — **Kevin Nash** (nWo Black & White, Jackknife Powerbomb)
3. `hall` — **Scott Hall** (nWo Black & White, Outsider's Edge)
4. `sting` — **Sting** (Crow, Scorpion Death Drop / Scorpion Deathlock)
5. `flair` — **Ric Flair** (The Nature Boy, Figure-Four Leglock)
6. `luger` — **Lex Luger** (The Total Package, Torture Rack)
7. `goldust` — **Goldust** (The Bizarre One, Shattered Dreams / Curtain Call)
8. `sid` — **Sycho Sid** (Master & Ruler of the World, Powerbomb)
9. `tatanka` — **Tatanka** (The Native American, End of the Trail)
10. `hollywood` — **Hollywood Hogan** (nWo, Atomic Leg Drop)
11. `diesel` — **Diesel** (Big Daddy Cool WWF, Jackknife Powerbomb)
12. `earthquake` — **Earthquake** (The Natural Disaster, Earthquake Splash)
13. `bulldog` — **British Bulldog** (Davey Boy Smith, Running Powerslam)
14. `slaughter` — **Sgt. Slaughter** (Cobra Clutch)
15. `jake` — **Jake "The Snake" Roberts** (DDT)
16. `andre` — **Andre The Giant** (Giant Elbow Drop / Sitdown Splash)
