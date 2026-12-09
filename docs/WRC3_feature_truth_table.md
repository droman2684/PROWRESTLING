# WRC3 — Feature truth table

Every feature claimed by the AAA-1 to AAA-7 and CM-1 to CM-6 commits, plus the 36 finishers, checked on
branch `3d-overhaul` (2026-12-08). Verdicts: **works** (checked as it stands), **fixed** (broken, fixed in WRC3),
**hidden** (works in code but no menu reaches it; left out of 2.0 until the named RC), **cut** (no player-facing
effect; claim withdrawn), **needs hands** (needs a person, here two pads).

How it was checked:

- **playbot**: `tools/playbot.py`, the real game window driven by its own input events, muted (`SDL_AUDIODRIVER=dummy`),
  save-writing scenarios in a scratch clone (`PLAYBOT_SCRATCH=1`). Screenshots looked at.
- **harness**: `tools/match_harness.py`, headless CPU vs CPU, 15 match types x 10 seeds.
- **probe**: a headless match driven through `handle_action` / `step_fixed_tick` with real buttons, or the
  Career/Federation model functions called directly with saves kept in scratch.
- **gate**: a required gate in `tests/run_all_gates.py` (50/50 pass).
- **code**: read the code path, including who calls it.

## AAA-1 — bug fixes, combat, commentary and audio, Ladder / No DQ / Custom Rules

| Claim | How checked | Verdict |
|---|---|---|
| Unified strikes, grapples, reversals, rope breaks | harness 150/150 decided; event probe over 40 CPU matches saw reversals and rope breaks | works |
| Broadcast commentary ticker | playbot exhibitions: commentary lines counted in every type | works |
| Audio: title, menu, entrance and victory music; SFX | playbot counts music scenes and sounds (muted output, calls counted) | works |
| Ladder match | playbot `exhibition:ladder` to a finish; harness | works |
| No DQ | playbot `rules:nodq`; weapon probe (no DQ for a chair shot) | works |
| Custom rules (KO only, 2 out of 3, Iron Man, finisher start, Submission Only) | playbot `rules:*` each to a finish | works; **fixed** Submission Only (X over a downed man now locks a hold, so it can end) |

## AAA-2 — combat climax, reversals, evade, referee AI, ringside, chain holds

| Claim | How checked | Verdict |
|---|---|---|
| Signature then finisher climax | event probe: signatures seen; finisher probe | works |
| Paired reversals | event probe: reversals in CPU play | works |
| Evade dodge | probe from guard + stick flick: 42 px sidestep, -10 stamina, DODGE! once per flick | **fixed** (was written but never called) |
| Referee AI: 360 view, counts, warnings, DQ | harness DQ finishes; weapon probe: warning then DQ in singles | works; CPU heels no longer DQ themselves by fouling after a warning (**fixed**) |
| Ref bump | probe: a falling man at speed through the ref bumps him | works |
| 4-sided ringside: weapons from under the apron | probe: X by the apron pulls CHAIR / KENDO STICK / TRASH CAN, A swings (21 dmg over 2 hits) | **fixed** (the pull was never wired; the old pickup compared "CHAIR" with "chair"). CPUs pull weapons only in no-DQ matches. No weapon prop is drawn in the hand yet (WRC8) |
| Suicide dive | probe: B in a rope run with the foe outside | works |
| Crawling cover | probe: X while down beside a hurt foe starts a pin | works |
| Chain holds and stamina siphon | event probe: Headlock Takedown, Front Facelock, Rear Waistlock in CPU play; siphon is in that hold code | works |
| GASSED state (fatigue, speed dip) | code: `is_gassed()` has no caller; the HUD shows a GASSED label at low stamina | **cut**: label only, no gameplay effect (stamina tuning is WRC5) |
| Double-teams, hot tags | event probe; harness tag 10/10 | works; **fixed** CPU tag-outs (the CPU's RING press was dropped) |
| Juggernaut / hulk-up, comebacks, table wins | event probe | works |

## AAA-3 — rendering

| Claim | How checked | Verdict |
|---|---|---|
| HDR RGBA16F bloom | playbot renderer report: `hdr_active`, `hdr_bloom` on (RTX 5060) | works |
| GPU dual-quaternion skinning | every playbot match renders 36 rigs; gate | works |
| Telephoto broadcast camera, canvas spring, flashbulbs, 3D VFX | playbot VFX counts in all 10 types; screenshots | works |

## AAA-4 — replays, entrances, rating, HUD

| Claim | How checked | Verdict |
|---|---|---|
| 60 fps alt-angle instant replay | playbot replay counts in all 10 types | works; **fixed** no replay on READY banners, labels cut on a whole word |
| Pyro / belt / rope entrances | playbot entrance screens in exhibition and Career | works |
| Calibrated match rating | playbot Career results | **fixed**: Career now records the rating it shows |
| Unified broadcast HUD | screenshots | works; mugshots need the untracked `build/arcade2d` (WRC13) |

## AAA-5 — 2P, menus, multi-man, KOTR, title ladders

| Claim | How checked | Verdict |
|---|---|---|
| Local 2P versus and co-op | playbot `2p:versus`, `2p:coop` on keyboard | works on keyboard; **needs hands** on two pads (WRC3.3) |
| Control-mode and Rumble-size choices in the menu | playbot `setup_toolbar` | **fixed**: mouse buttons added (were F8/F10 only) |
| Left-stick menu navigation, LT/RT tabs | gate with a fake pad | works in the gate; **needs hands** on a pad |
| Triple Threat, Fatal 4-Way, Chamber, Survivor Series, WarGames | harness to a finish; playbot started each through the game's own `new_match` in the real window (see below) | works; **hidden**: no menu offers them (WRC5.4) |
| King of the Ring | code: `KOTRBracket` in `multiman3d.py`, no 3D screen | **hidden** (WRC5.4) |
| World title ladder | playbot `ladder`: 14 bouts to a new champion | works |
| IC and Tag title ladders | code: no menu path | **hidden** (WRC5.4) |

## AAA-6 — Living Universe, angles, CAW, booker

| Claim | How checked | Verdict |
|---|---|---|
| Career 3D angles (AngleDirector) | playbot `career_year`: an angle every PPV week | **fixed**: every angle crashed (`build_live_items` missing) |
| Auto-rivalry blowoffs (Federation) | playbot `federation_year`: feuds built to Blood Feud (heat 100) and were booked on the card | works |
| Federation GM Ratings War, weekly ratings, fatigue/morale, MITB cash-in | code: methods exist, nothing calls them, no screen shows them | **hidden** (WRC12.4) |
| CAW suite (create a rookie) | playbot `career_promo` creates a rookie and plays | works |
| Claude Booker 2.0 | the overlay opens and shows whether the `claude` CLI was found; a real booking sends data to Claude and was not run | works as an optional extra; default booker is WRC12.2 |

## AAA-7 — modular UI, build, gold master

| Claim | How checked | Verdict |
|---|---|---|
| Modular `ui3d` package | menu crawl: 26 buttons on 12 screens, no crash or dead end | works |
| PyInstaller bundle in step with the source | not rebuilt in WRC3 | moved to WRC14 |
| Gold-master gate list | `run_all_gates.py` 50/50 | works (list rebuilt in WRC2) |

## CM-1 to CM-6 — Career

| Claim | How checked | Verdict |
|---|---|---|
| CM-1 Rookie CAW and 36-legend careers | playbot new rookie career; legend picker screenshots; model probe for both | works; **fixed** header and legend-name overlaps |
| CM-2 RPG gym: stats, perks, managers, finisher | playbot `career_gym`: STR bought (-5 SP, OVR 81 to 82), Iron Chin perk bought, Elizabeth hired, finisher changed | works |
| CM-3 3D promos and weekly actions | playbot `career_promo` | works |
| CM-4 12-PPV calendar | playbot `career_year`: 48 weeks, 12 PPVs played live, into year 2 | works |
| CM-5 title path: title shots, MITB, cash-in | model probe: legend and rookie win the World title; month 8 MITB ladder won, cashed in, title won | works |
| CM-6 Hall of Fame | model probe: 6 of 6 milestones, inducted (file kept in scratch) | works |

## Finishers

| Claim | How checked | Verdict |
|---|---|---|
| 36 finishers, one per rig | finisher probe | works: 29 landed in plain CPU play; the other 7 (Bam Bam, Diesel, Flair, Hogan, Honky, Jake, Mountie) landed from a full meter (in CPU play their matches end too soon) |

## Modes played to a finish

| Mode | How checked | Result |
|---|---|---|
| 10 exhibition types | playbot `exhibition:*` | 10/10 to a finish |
| All 15 match types | harness, 10 seeds | 150/150 decided |
| Multi-man (5) | playbot `multi:*`, CPU vs CPU in the real window | 5/5 to a finish: Triple Threat and Fatal 4-Way by pinfall, Survivor Series by pinfall, Chamber and WarGames by cage escape (WRC5) |
| Career, one year | playbot `career_year` | 48 weeks, 12 PPVs |
| Federation, one year | playbot `federation_year` on a scratch save | Y1 M4 to Y2 M1 in the last run (41 shows, 9 PPVs watched live, TV and PPV in week 4 each month); M1 to M3 in earlier runs on the same save. Federation labels **fixed** to fit |
| Title ladder | playbot `ladder` | new champion |
