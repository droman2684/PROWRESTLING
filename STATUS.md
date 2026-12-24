# Status

Version 2.0.0 · branch `3d-overhaul` · updated 2026-12-24 (WRC16–WRC37 complete; WRC38.1–38.3, the referee and a body layer on every move, done; 38.4 has every move under 0.4 s between poses, 0.25 s not reached everywhere; WRC39, comebacks and no slow motion, done)

**Official active backlog:** [`docs/BACKLOG.md`](docs/BACKLOG.md) (`WRC16`–`WRC45`). All future sessions should direct back to `docs/BACKLOG.md`, tick checkboxes as tasks land, put task IDs (e.g. `WRC21.1`) in commit messages, and keep this file current.

The prior v2.0.0 plan ("Wrestling 3D — AAA RC Plan", WRC1–WRC15; no WRC4, since IP clean-up was dropped because the game is for personal use) is complete below.

## Done: WRC1 — Repo safety and one source of truth

- Done: the 3D rigs (`build/live`, without its rebuildable `cache/`), the 49 pose files and `EmpireProWrestling.spec` are tracked, with the rigs and poses in Git LFS.
- Done: one version string in `src/version.py`, used by the window title, crash reports and the exe's file properties.
- Done: a new README, this STATUS and CLAUDE.md; 44 older root docs are now in `docs/archive/root_2026-12/`.
- Done: stale 2D, HD-2D and WrestleFest builds removed from `dist/`; branch and LFS files pushed to the GitHub remote as the off-machine backup.
- Gate: a fresh clone passed `src/exhibition3d.py --smoke-match` and rendered a live match.

## Done: WRC2 — Green gates

- Done: all 91 gate files run and sorted. 36 that test the archived 2D game are in `tests/retired_2d/` (README there); five stale 3D gates were fixed; the 14 visual references were re-recorded after checking the screenshots.
- Done: `tests/run_all_gates.py` runs the 50 required gates 4 at a time (`-j`), reports every failure, exits non-zero, kills hung gates, runs the render timing gate on its own, and fails if a gate changes your saves (restoring them from a backup) or a tracked file. `--deferred` also runs the 4 gates owned by later RCs.
- Done: `tools/match_harness.py` plays seeded CPU-vs-CPU matches of all 15 match types (`--modes`, `--seeds`, `--json`) and exits non-zero if one goes undecided.
- Done: crash reports carry the version, screen, match state and GPU; `tools/shot3d.py` takes headless screenshots and a render bench.
- Fixed from the harness: Ladder (the CPU's Y became a rope run), Last Man Standing (knockdowns too short to count out), Hell in a Cell (the sim wall sat inside the ropes, so rope runs never rebounded), CPU pins by the ropes (56 rope breaks in one tag match), Triple Threat pin break-up loops, Triple Threat (the CPU always broke up pins, and stopped to hit the pinner instead of covering), and Tables (the CPU had no plan; pressing RING without a table crashed).
- Gate (commit 5e45430): `run_all_gates.py` 50/50 with exit 0, and `match_harness.py --seeds 10` decided 150/150 matches, 15 match types × 10 seeds.

## Done: WRC3 — Feature truth pass

- Done: `docs/WRC3_feature_truth_table.md` marks every AAA-1 to AAA-7, CM-1 to CM-6 and finisher claim as works, fixed, hidden, cut or needs hands, with how it was checked (playbot in the real window, the harness, headless probes, gates or a code read).
- Done: played by `tools/playbot.py` (muted): all 10 exhibition types, the custom rules, 2P versus and co-op on keyboard, the Title Ladder to a new champion, a Career year (48 weeks, 12 live PPVs), a Federation year, the five multi-man modes, and a crawl of every menu button (no crash, no dead end).
- Fixed: Career angles crashed every PPV week; Submission Only could never end; replays fired on READY banners; Career saved no match rating; CPU heels disqualified themselves by fouling after a warning; CPU tag-outs were dropped; the evade dodge and the under-apron weapon pull were never wired to a button; mouse buttons for control mode and Rumble size; header and label overlaps on the Career, Ladder and Federation screens (`studio_ui.fit` now cuts text by width on a whole word).
- Hidden until a later RC (no menu reaches them; the code stays): the five multi-man modes (reachable since WRC5.4), King of the Ring, the IC and Tag title ladders; the Federation GM Ratings War, weekly ratings, fatigue/morale and MITB cash-in (WRC12.4); custom belts and arenas, and undo of a booked plan (WRC12).
- Cut: the GASSED state has no gameplay effect (`prototype.is_gassed` has no caller); the HUD label stays. Stamina tuning is WRC5.
- Open: WRC3.3, 2P on two pads, needs a person with two pads (keyboard 2P works).
- Gate: the truth table has no unchecked rows; the menu crawl and the long playthroughs found nothing reachable that crashes or dead-ends. 50/50 gates; harness 150/150 decided.

## Done: WRC5 — Combat core

- Done (5.1): one kick-out system, the needle. The HUD-free escape, the pin tension bar and the heartbeat needle are gone; Fighting Spirit fires off a 2.9 near-fall. CPU kick-outs weaken with damage (`match_manager.CPU_KICKOUT_DMG_WEIGHT`, a feel setting).
- Done (5.2): authored counters. Every throw, signature and finisher has a reversal (`prototype.PAIRED_REVERSAL_MAP`); a read strike is caught and thrown (`STRIKE_COUNTERS`: arm drag, leg sweep, spinebuster ...); a leg drop or splash on a man who reads it rolls away and the attacker eats the mat.
- Done (5.3): five archetypes (powerhouse, technician, showstopper, brawler, dirty heel) each have 3 top-rope, 3 corner and 3 ground moves (`prototype.ARCHETYPE_MOVES`), with new dive and corner poses in `render3d/sim_bridge.py`.
- Done (5.4): the five multi-man modes are on a second page of the Exhibition type screen (the MULTI-MAN tab, or down from the bottom row). Iron Man and Submission Only are custom-rule pills. King of the Ring and the IC / Tag ladders stay hidden.
- Done (5.5): `tests/test_wrc5_rules_gate.py` plays DQ, count-out, rope breaks, tags, eliminations and falls count anywhere. Fixed from it: a Survivor Series or Elimination Chamber fall ended the whole match (it now eliminates one man), and a Chamber could be won by climbing out.
- Done (5.6): `tests/test_wrc5_balance_gate.py`, 30 seeded singles matches against bands fitted to the CLASSIC pace (length, near-falls, pins, finishers, reversals, move variety, win split). The phase9 gate (METHODICAL) is required again, its length floor now matching the sim's tuned 3-5 minute pace.
- Gate: rules scenarios pass and the balance gate holds on 30 seeds (1.9 game min, 1.0 near-falls, 1.6 finishers, 2.6 reversals, 12.7 distinct moves a match).

## Done: WRC6 — Animation quality

- Done (6.1): sprint foot locking. A run grounds on the planted boot and holds its height in flight, landing boots pin from touchdown, boots planted mid-crossfade stay put, and the turn off the ropes takes lifted pivot steps. Slide p95 0.7 / 0.8 / 1.9 in (HBK, Bret, Vader; was 9.3 / 8.8 / 6.2); `tests/test_wrc6_foot_lock_gate.py`.
- Done (6.2): a running dropkick lands the attacker on his back for a beat (no cover or pick-up on that self-bump) before the normal get-up; a man who went down face-first pushes up off his front.
- Done (6.3): 25 CMU clips (was 11) plus the Meshy walk and run; 14 new trials in `tools/mocap_import.py`, which now merges into `assets/anim3d/mocap_clips.npz` instead of overwriting it (the Meshy walk and run survive) and finds clean gait cycles in long, wandering trials. In the game: each archetype's walk carries a captured posture and arm carriage (powerhouse heavyset, showstopper cool, dirty heel macho, brawler angry; the legs, foot locking and arm swing stay the base walk's); the CPU's taunt is a captured clip per archetype (flex, cheer, wave, upset, jawing) instead of one frozen frame, and the winner keeps both arms up while that clip moves his body and head; a hurt man walks by the body part the last big move hit (a limp or dragged leg for leg holds, a new `legs` sell zone; an achey walk for the back; a stumble for the head); a worn man's rope run sags toward a captured jog. `tests/test_wrc6_walk_gait_gate.py`: the layers add no foot slide (selling the legs 3.2 -> 2.2 in p95).
- Done (6.4): `tools/blend_audit.py` plays CPU matches on the live rigs and finds pops (a one-frame bone jump far bigger than its neighbours'), filed by state change. Pops fell from 58 to about 21 per 1000 wrestler-frames, and pops of 8 in or more outside paired moves to about 1 per 1000. Fixed: a released boot re-locked at once on the gait's spot (it now finishes a lifted catch-up step, timed to the distance); remembered feet and hands left out the grounding offset; the grounding dropped the body 2 in in a frame (it now lowers at 40 in/s); arms leaving IK for FK jumped 4-5 in; the wake-up mash skipped the selling pose ahead (the renderer keeps its own down clock); hit reactions switched type mid-way when the attacker's strike ended; the lock-up reach started from the old body frame; a struck body snapped in one frame (the recoil now ramps over 40 ms; strike fades 0.05 -> 0.07 s). `tests/test_wrc6_blend_gate.py`.
- Done (6.5): `tools/contact_audit.py` checks every grapple on five light/heavy body pairs at every keyframe. A gripping hand now holds skin: each hand goes to the reachable skin point nearest its socket, and the reach pull closes the whole gap in up to three passes (before, it closed 55% with a cap). Hands within 3 cm of the victim's skin went to 969 of 970; before, 64% were within 3 cm even of their sockets, and the worst was 55 cm short (Razor's Edge). Victims laid on the mat: 665/665 within 3 cm (bounce keyframes may only not sink). `tests/test_wrc6_contact_gate.py`.
- Done (6.6): a holding hand curls to the grip shape (the rigs have no fingers; the fist morph at 0.55) in lock-ups, throws until the impact, holds, submissions, the whip and corner moves. A cover's pressing hand is nearly flat, the punching hand in the corner is a fist, and downed men's hands stay open. `tests/test_wrc6_hand_shape_gate.py`.
- Done (WRC6 gate): `tools/anim_review_sheet.py` steps all 42 paired moves at 60 fps on two body pairs, checks for pops, boot slides and floating contact, and renders the review sheet (`--sheet DIR`). Pops inside moves fell from 1527 to 30 in 84 move runs. Every on/off switch in `evaluate_grapple_pair` is now a weight across its segment: the victim leaving or landing on his feet, the attacker's planted boots, the reach pull, the skin grip, the near-side choice of a grip and the hands' left/right sides. Hands fade to the model's own FK hand, and a gripping hand keeps hold of one skin vertex for the whole move (state kept per interaction). Contact: 980/980 gripping hands within 3 cm of the skin, 670/670 victims laid on the mat. `tests/test_wrc6_review_sheet_gate.py`. The deferred rc1/rc2 gate measures the fallback figure actors, not the live rigs, and still reads 7.2 in of body overlap.

## Done: WRC7 — AI

- Done (7.1): difficulty retuned (`difficulty3d.TUNING`); `tools/difficulty_bench.py --skill casual|expert`. The bench gate has the expert bot winning 75/67/50/9 % EASY..LEGEND and a casual bot 75 % on EASY, 0 % on HARD.
- Done (7.2): CPU corner double-teams (DOUBLE CLOTHESLINE / HART ATTACK) with a worn opponent near the own corner, partner on the apron; a man backed into the attacker's corner counts. Six tag matches: 3 double-teams, saves on 26 of 40 pins, 8 tags, 3 hot.
- Done (7.3): pairing off (a crowded target costs more), Rumble targets hurt men near the ropes, hurt men step off the ropes. Three on one in 0.2 % of samples; hurt men on the ropes 10 % vs fresh 35 %.
- Done (7.4): the CPU finisher waits for 40+ damage (or 2 min, or 20 s full meter); a miss waits 2.5 s. First finisher at 73 % of the match; move tier rises 1.41 -> 2.14 by thirds.
- Gate (commit 4e30f50): 66/66 gates, with `test_wrc7_ai_bench`, `_tag_tactics`, `_multiman_tactics`, `_pacing` and `difficulty_tools` (back from deferred).

## Done: WRC8 — Camera and rendering

- Done (8.1): cage, Hell in a Cell, WarGames and Chamber walls are cut away along the line of sight through each wrestler (`Renderer.cage_cuts`, dithered edge). `tools/occlusion_audit.py`: hidden wrestler pixels 17 % -> 0.0 % (cage), 15 % -> 0.0 % (HIAC).
- Done (8.2): the ref's slap meets the mat on the count tick (HUD badge, banner and call fire on it). The ref walked to the pin anchor, which is in the pair frame during 3D interactions (up to 215 px off); `Interaction.ref_xy()` gives the world position, he kneels beside the pinned man and the count waits until he is within 115 px.
- Done (8.3): ring spill lights the front rows; `feel.crowd_pop()` stands up the section nearest a slam, dive or finisher; follow-spots at high excitement.
- Done (8.4): `tools/visual_regression.py` has 35 scenes, adding every match type and ring theme. Per-wrestler render caches (keyed by `id()`) reset per match (`sim_bridge.reset_match_caches`), so frames are reproducible.
- Gate (commit a2d1ee7): 70/70 gates, with `test_wrc8_occlusion`, `_ref_count`, `_crowd`, `_visual_baselines`.

## Done: WRC9 — Broadcast presentation

- Done (9.1): voiced two-person commentary. `tools/bake_voices.py` speaks every fixed piece of the commentary scripts and every name, move and arena that fills a slot (Windows speech, Microsoft David; the colour man is shifted faster and higher), into `assets/voice/voices.npz` (904 clips, 19 min, Git LFS). `voice_bank` joins a line's clips as it reaches the ticker, on its own mixer channel (CH 7). The ticker stays as the fallback. A WAV in `voice_override/<voice>/<spoken text>.wav` replaces a clip.
- Done (9.2): `ring_announcer.py`: the match-type call, the title line, introductions (nickname and name, tag teams, multi-man) during the entrances, then the winner and how the match was won. It has a slower, deeper voice with an arena echo and a lower-third card. The booth stays quiet while he talks. Skipping the entrances skips the introductions.
- Done (9.3): each archetype has its own entrance theme (`tools/bake_music.py`, synthesized, `assets/music/theme_*.wav`). It starts as each man walks out (`audio3d.set_entrance_theme`). Pyro, camera cuts and skipping were already there.
- Done (9.4): the replay buffer holds 8 s. 2.9 near-falls get an auto replay of the cover and the kick-out, alongside finishers and big spots. Pause > REPLAY opens the replay menu: scrub, pause, five cameras (reverse, hard cam, ringside, overhead, tight) and 0.25x / 0.5x / 1x.
- Done (9.5): the nameplate shows HEALTH, a bar that drains green, amber, orange, red in four segments with the phase in words, plus STAMINA and MOMENTUM rows. Labels are 13 px and bars 10–16 px. The limb bars sit under the plate. `tools/shot3d.py --hud` takes screenshots with the HUD.
- Gate (commit bea63c6, 71/71 gates): `test_wrc9_broadcast_gate`: the same seeded match with presentation on (HUD, voices, announcer, replays) and off plays out tick for tick the same, with presentation on at 1.2x the wall time (budget 1.75x + 4 s).

## Done: WRC10 — Audio

- Done (10.1): original title, menu and victory music beside the five entrance themes (`tools/bake_music.py`, loudness-matched to the WrestleFest pack). Settings > MENU MUSIC switches CLASSIC (the pack, the default) / ORIGINAL.
- Done (10.2): landings are layered by the move's weight (slam: + body thud; heavy: + ring rattle; finisher: + bounce), and the body's weight class sets the thud (light / heavy / super) and level (`sfx.IMPACT_LAYERS`, `sfx.impact_weight` set by the rules before the landing).
- Done (10.3): `crowd3d` builds over a match: each near-fall, comeback and finisher leaves it hotter (`drama`), the count swells it on one and two, and a finisher pops the building.
- Done (10.4): Settings screen (title > SETTINGS): master, music, effects, crowd and commentary volumes and the menu-music style (`audio_mix`, `settings3d`), saved to game_settings.json and applied live.
- Gate (commit b751404, 72/72 gates): `test_wrc10_audio_gate` runs `docs/WRC10_audio_checklist.md`. At 100 % everything (loudest crowd, finisher with all layers, pop, bell, commentary, victory music, all at once) the mix peaks at 0.83 (CLASSIC) / 0.91 (ORIGINAL). It found the booth voice and the new layers too hot (1.20 first), fixed by a booth gain and lower layer levels.

## Done: WRC11 — Controls and accessibility

- Done (11.1): SETTINGS > CONTROLS remaps every move on the keyboard and the pad (`controls3d`). A key already in use moves to the new action (the old action keeps its other key, or swaps); movement, menu, pause and F-keys are refused; a taken pad button swaps. It writes controls.json, which the match reads.
- Done (11.2): every menu takes the mouse. The results screen was the one without targets: its ENTER / ESC hints are now buttons, and the pointer shows on it and on the pause menu. The ring announcer's result call now sits above the result card instead of over its rating.
- Done (11.3): pad rumble on hard hits (scaled by the damage), reversals, kick-outs and finishers (`rumble.py`).
- Done (11.4): Settings: colour mode (Deuteranopia / Protanopia / Tritanopia, Okabe-Ito colours for the status bars and sides), text size (100-120 %), HUD scale (90-125 %), camera shake, flashes (on / reduced / off: impact starbursts, crowd flashbulbs and follow-spots) and rumble strength (`accessibility.py`).
- Gate (commit f883c50, 74/74 gates): `test_wrc11_controls_gate` (remap conflicts, settings, palettes, shake / flash / rumble settings, mouse targets on every menu) and `test_wrc11_bots_gate`: `tools/playbot.py` scenarios `pad_match` (a virtual controller only: D-pad and A through the menus, stick and buttons in the match, B off the result) and `kbm_match` (menus and the result button by mouse, the match on held keys) each play from the title screen to a decided match with P1 landing offence, and back to a menu.

## Done: WRC12 — Career and Federation depth

- Done (12.1): one shell. The browser desk (`web_app.py`, `web_ui/`, `start-browser.bat` and its gate) is in `archive/web_desk/`. Its README lists each desk feature next to where the game now has it. The one feature the game lacked, the money and ratings view, is the Federation OFFICE tab.
- Done (12.2): the booker is rules-based by default (`booker_rules.py`). It books hot rivalries first, rests tired wrestlers, uses only signed wrestlers, and never books anyone twice on a card. The Claude booker is still offered when a local `claude` CLI is found.
- Done (12.3): Career depth (`career_depth.py`, Career hub STORY tab).
  - Five storylines (underdog, grudge, monster, redemption, gold) pay out overness, skill points, money, a rank or a title shot.
  - Injuries come from wear and damage and cost attributes until they heal. Rehab halves them.
  - Pay is per show. Contract talks arrive as a dilemma 2 weeks before a deal ends.
  - A title path shows each step to the World title.
- Done (12.4): Federation depth (`fed_depth.py`, Federation OFFICE tab).
  - Every show gets a TV rating against a rival show, plus gate, production cost and profit.
  - Morale moves with booking and feeds match quality.
  - Contracts, salaries and expiries. Free agency: sign and release in the OFFICE tab; the AI re-signs and signs too.
  - Each title's full lineage, with defences per reign.
- Done (12.5): `save_schema.py` versions every save kind (Federation 5, Career 1, Title Ladder 1, match records 1). Migrations run one step at a time, and a save from a newer game is refused. `tests/fixtures/saves/` holds saves captured from the pre-WRC12 game.
- Done (12.6): `tools/fed_soak.py --years 10` runs 600 shows and checks every card. It checks:
  - no double booking, only signed workers, ratings in range, champions signed and the roster within bounds;
  - each year's economy, and that the save round-trips.
  - It found a bug older than WRC12: 446 of 600 cards had someone booked twice. Rivalry injection overwrote a slot without checking the rest of the card. Fixed: the booker now checks the rest of the card first, and a final pass removes any repeat.
- Gate (commit 6280dbc, 74/74 gates): `test_wrc12_gate`.
  - One shell; the rules booker, with the Claude booker optional; Career story, injury, contract and title shot, plus a 10-year career.
  - Federation ratings, morale, sign/release and reign defences.
  - Every fixture loads through the real loaders and plays on; a newer save is refused.
  - The 10-year soak passes (budget $151k–$346k, the promotion wins 29–39 of 60 nights a year).

## Done: WRC13 — Roster

- Done (13.1): one roster source. `roster.game_ids()` (`roster_store.py`) is the 36 legends with a live rig, then the player's created wrestlers. Exhibition, Career, the Federation, the Title Ladder, the Claude booker and Rumble fill all draw from it. The other legends stay defined, so old saves and art still resolve, but a stored legend asked for gets a roster stand-in. Every roster wrestler has a rig, so the figure-actor fallback no longer draws wrestlers.
- Done (13.2): main menu > ROSTER, the roster editor (`ui3d/roster_editor.py`). It edits name, nickname, alignment, finisher and its type, attire colour, and the seven ratings. Legend edits are saved apart from the shipped data in `roster_overrides.json` and applied at start-up; RESET restores the original. Created wrestlers are saved in `custom_wrestlers.json`.
- Done (13.3): CREATE WRESTLER takes a typed name and a body, one of the 36 rigs. The wrestler wears that rig, with its skeleton, mesh and every clip, in their own attire. `render3d/attire.py` recolours the rig's gear pixels, keeping their shading, skin, hair and gold trim, and the result is cached in `build/live/cache`. The menu portraits and the HUD face are rendered from it.
- Done (13.4): EXPORT writes `exports/<id>.wrestler.json`; IMPORT reads one back. A created wrestler becomes a new created wrestler; a legend's file brings back that legend's edits. Bad files, files from a newer game and files needing a rig this game lacks are refused.
- Also fixed:
  - SETTINGS (and CONTROLS) crashed when opened from the title screen before any match: the loop treated them as a match screen. This dated from WRC10/11.
  - The rules booker benched the bottom of the roster, 0 of 40 shows for some wrestlers. Now anyone out for 6+ shows gets the weekly opener, and each show sat out raises a wrestler's priority. Hot feuds (heat 70+) take the opener otherwise, and the main event leaves the hottest free feud for the rivalry slot.
  - `run_all_gates` gives each gate an empty roster folder (`FPSPW_ROSTER_DIR`), so the player's created wrestlers never reach a gate.
- Deferred gates settled:
  - `test_active_roster_gate` was rewritten for the one roster source.
  - `test_render3d_rc1_rc2_gate` (figure-actor collision) is retired to `tests/retired_2d`, since the figure only draws the referee now.
- Gate (76/76 gates): `test_wrc13_roster_gate`.
  - One roster source; editor edits load on the next start, and reset restores the original.
  - Attire recolour: the gear takes the attire hue and skin is untouched.
  - Import/export, including refusals.
  - A created wrestler decides all 15 match types, a Career match and Federation bookings.
  - Playbot creates a wrestler in the editor, then plays singles and tag as them to a result. SETTINGS, CONTROLS and ROSTER open from the title screen.

## Done: WRC14 — Performance and shipping

- Done (14.1, 14.2): `tools/frame_budget.py` times the whole frame (sim, scene, render, broadcast HUD, composite) at 1920×1080, with the live rigs, as the game runs. On the RTX 5060, 900 frames each, HIGH preset (p95 / average):

  | Match | p95 | Average |
  | --- | --- | --- |
  | Singles | 10.3 ms | 158 fps |
  | Tag | 13.1 ms | 116 fps |
  | Fatal 4-Way | 15.5 ms | 94 fps |
  | Survivor Series | 13.5 ms | 100 fps |
  | Rumble | 10.1 ms | 141 fps |
  | HIAC | 10.3 ms | 159 fps |
  | WarGames | 10.2 ms | 150 fps |
  | Cage | 10.0 ms | 157 fps |
  | Ladder | 9.0 ms | 141 fps |

  Before this work, tag (17.5 ms) and Survivor Series (20.5 ms) were over budget.

  In the game window at 1920×1080 (`tools/live_fps.py`, per-frame work logged with `FPSPW_FRAME_LOG`), the entrances run at p95 6 ms and the match after them at p95 10 ms. The second man's entrance used to stall for 363 ms: his 4096 px texture was decoded on his first frame. Textures are now decoded on a background thread at match start, and for the next two Rumble entrants as it goes. The worst entrance frame is now 42 ms.

  The frame is CPU-bound in Python rig posing, not on the GPU. The fixes:
  - The HUD overlay uploads the pygame surface's own buffer (BGRA swizzle) instead of `tobytes` (2.3 ms a frame).
  - Faster rig maths: `rig_solver` 3-vector helpers, a shared identity matrix, and live-rig bone matrices written in place.
  - A vectorised joint speed-limit check that skips the per-bone loop when nothing exceeds its limit.
  - Memoised plain poses: footwork asks for the same pose several times a frame.
  - Rope tubes built for all 12 strands in one batch (1.8 to 0.6 ms).
  - Wrestlers waiting on the apron pose at 30 Hz, or 20 Hz with four or more on the apron. Survivor Series has six.
- Done (14.3): Settings > GRAPHICS picks HIGH or LOW (`src/graphics_preset.py`).
  - HIGH: 4× MSAA and a 2048 shadow map.
  - LOW: no MSAA, a 1024 shadow map, the 3D scene drawn at 720p at most and stretched to the window (the HUD stays sharp), and 60 % of the crowd (the front rows stay full).
  - The choice is saved in `game_settings.json` and applies at the next start; the row shows "(RESTART)" until then.
  - Never set: integrated graphics (Intel UHD / Iris, Radeon Graphics APUs, software GL) start on LOW.
  - A renderer the GPU refuses falls back to LOW, then to a 512 shadow map, with a toast; the game keeps running.
  - On this machine LOW changes little, since the frame is CPU-bound.
- Done (14.4): the build is 428 MB, down from 1.7 GB (zip 307 MB).
  - The spec leaves out the archived HYBRID HD-2D atlas (597 MB); F6 now says it is not in this build.
  - Rig textures ship as JPEGs (`tools/package_release.py` converts them; 19 MB to 2 MB each, no visible change). `live_rig.tex_path` loads the PNG in the dev tree and the JPEG in the build.
  - From the cache, only the derived rig data and the menu portraits ship, never the player's recoloured attire.
- Done (14.5): budgets are cold start 8 s and match load 4 s (`tools/load_budget.py`). Measured:
  - dev tree: cold start 1.65 s, match load 2.06 s, 2.45 s to the bell;
  - packaged exe: cold start 1.3–1.5 s.
  The game writes `FPSPW_READY_FILE` on its first title frame, for the exe timing.
- Done (14.6): `installer/Install.bat` + `install.ps1`, a per-user install with no admin rights, to `%LOCALAPPDATA%\EmpireProWrestling` or `-Dest`.
  - It adds Start-menu and desktop shortcuts and writes an `Uninstall.bat`.
  - Upgrades replace `_internal` wholly, so no stale files are left, and never touch saves or settings. Uninstall keeps them too.
  - `tools/package_release.py` builds the app, fails at 1 GB or more, and writes `dist/EmpireProWrestling-<version>-win64.zip`, which holds the app and the installer.
- Also fixed:
  - Playbot waited frame counts meant as seconds. Since the game reaches 144 fps, `pad_match` pressed B before the result screen took input (after 1.5 s). It now waits in real time (`Bot.wait_s`).
  - The resize handler used the requested window size, not the one the OS gave.
- Gates (78/78):
  - `test_wrc14_release_gate`: presets and the Settings row; JPEG texture fallback; spec contents and built-app size; the ready marker; installer install, upgrade and uninstall in a temp folder, saves kept.
  - `test_wrc14_perf_gate` (runs alone): p95 under 16.7 ms at 1080p in singles, tag, Fatal 4-Way and Survivor Series; the game-window entrance and match under budget, with no 100 ms stall; load budgets.

## Done: WRC15 — Final QA and the 2.0 release

- Done (15.1): `test_wrc15_release_gate` plays the WRC5 rule scenarios at 6 seeds with 3 pairs of wrestlers. They cover DQ, count-out, rope breaks, tags, eliminations and falls count anywhere.
  - Fixed from it: the rope-hold scenario asked for a hold while the attacker was still getting up from an earlier knockdown (seed 7). This was the scenario's setup, not the rule.
- Done (15.2): `tools/long_runs.py` played 20 CPU-vs-CPU matches through the menus in the game window, with presentation on. Report: `docs/qa/wrc15_long_runs.json`.
  - All 20 were decided: the 10 exhibition types, the 5 multi-man modes, and KO only, submission only, 2 out of 3 falls, Iron Man and finisher start.
  - Lengths ran from 1.0 game minutes (No DQ) to 9.6 (the 20-man Rumble), with Survivor Series at 7.1.
  - The 10-year Federation soak played 600 shows with no problems.
- Done (15.3): saves made by earlier 3D builds' own code load and play on. Fixtures are in `tests/fixtures/saves/*_build_<commit>.json`, from 22ad825 (the first official 3D game) and f883c50 (WRC11): Federation, Career and Title Ladder each. The player's own saves (repo root and the 1.x install) load too; they are read from copies, never written.
- Done (15.4): `tools/playtest.py` played every mode (Exhibition, Career, Title Ladder, Federation) twice, from the title screen to a played result and back to the mode's menus. Report: `docs/qa/wrc15_playtest.json`; all 8 runs passed.
  - On a controller alone: D-pad, A / B / RB through the menus, and the stick and buttons in the match.
  - On keyboard and mouse: the menus by mouse, the match on the keyboard.
  - Fixed from it, in playbot: match caps counted frames as if the game ran at 60 fps, so a 20-man Rumble was cut off after 8 real minutes. The caps are now real seconds.
- Done (15.5): version 2.0.0, `RELEASE_NOTES.md` and the README (install, build and checks). `FPSPW_USER_DIR` and the user-data paths are in place, so gates and tools never touch the player's saves.
  - No open crash reports: the three in `crash_report.log` (2026-12-05) come from the archived 2D variants and a test run under the dummy video driver.
- Gate (79/79 gates): `test_wrc15_release_gate` (the rules at 6 seeds, the long-run and playtest reports for 2.0.0, old saves, release docs, no open crash reports), with every earlier gate, the balance gate and the soak.
- Release: `dist/EmpireProWrestling-2.0.0-win64.zip`. It installed over a copy of the 1.x install with its saves kept, and the installed exe played a smoke match. Tagged `v2.0.0` locally; not pushed.

## After 2.0

- Tables is cut: it is gone from the Exhibition menu, Federation booking (the Great American Bash is now a No DQ show; the WrestleMania opener and the rotating TV stipulation use No DQ) and Career scheduling. A Tables match booked in an old save plays as No DQ. The engine code (`match_modes3d` TablesMatch) stays, still covered by its mode gate.
- WarGames has no cage escape (the Chamber already had none): only a pin or submission wins. CPUs still climb the walls to dive. Harness, 8 seeds each: WarGames 8/8 by pinfall, 2.4 game min average (was 0.8, mostly escapes); Chamber 8/8 by elimination, 4.7 min.
- Leg and foot realism pass. The live rig keeps every leg inside a human's joint ranges (`src/render3d/live_rig.py`):
  - the knee is a true hinge (its axis comes from the hips, and the thigh and shin twist to keep it square, so a knee no longer bends sideways);
  - the hip turns at most 40 deg, flexes to 100-125 deg (more with the knee bent), extends to 40 deg (70 with the boot pushing off the mat), spreads to 50 deg and crosses to 25 deg; past that, the whole leg turns back about the hip, so a kick lands lower;
  - the shin twists at most 30 deg (less when straight), and the foot turns at most 18 deg past it;
  - the boots never cross;
  - a foot asked for somewhere no forward-bending knee reaches gets as close as it can with the knee facing front.
  Paired moves and aimed kicks keep their authored legs (no hip range cap; their contact is posed against the other body). The fist, knee, elbow and leg drops are grounded, so the boots no longer go 12 in under the mat.
  - Measured by `tools/leg_audit.py` (CPU matches, every leg every frame; `--moves` for the paired moves; `--shots` for close-ups). Before: knee bent sideways 519/1000 leg-frames, foot turned past range 115, hip turned past range 21. After (singles, tag and cage, 2 seeds, 115,200 leg-frames): every check under 2/1000; the worst are a knee 3-4 deg past the sideways limit in getup crouches (1.7) and boots slipping or turning in thrown victims. Aimed kicks skip the hip range cap (their chamber reaches ~170 deg; capping it made the big boot miss by 6 in): 3.8/1000 over the hip-flex limit, all kicks.
  - Walk stops step instead of skate: a catch-up step lifts with its length (a 25 in step back to the stance cleared the mat by under an inch, and the joint speed limit had been hiding a 22 in boot slide), and a boot travelling in a cross-fade into a standing pose lifts.
  - Gate: `tests/test_leg_realism_gate.py`. Posing costs about 0.14 ms more per body. Full gates: 79/80 (the perf gate fails on this machine with the committed 2.0.0 code too).
- Menu art for the ROSTER title tile and the ELIMINATION CHAMBER match card (`assets/ui3d/tile_roster.png`, `tile_elimination_chamber.png`), rendered in the game's own engine by `tools/make_menu_tiles.py`: the wrestlers' cut-outs lined up on a lit stage, and a Chamber match from a low corner camera. The rest of the multi-man page (Triple Threat, Fatal 4-Way, Survivor Series, WarGames) has rendered art too, each a CPU match of that mode.

## The game today (survey of 2026-12-08)

| Thing | Count | Where |
| --- | --- | --- |
| Wrestlers with 3D models | 36, plus a referee and 2 test harness rigs | `build/live` |
| Roster entries | 63 in `roster.FULL_ROSTER`; 5 in `assets/roster_active.json` | `src/roster.py` |
| Exhibition match types | 14 (9 + the multi-man page) | `MATCH_TYPES` in `src/exhibition3d.py` |
| Title-screen modes | Exhibition, Career Mode, Title Ladder, Federation | `TITLE_TILES` in `src/exhibition3d.py` |

## Done: WRC16 — Truth, Pacing & Honesty

- Done (16.1): 3D low-poly weapon props (`chair`, `kendo_stick`, `trash_can`, `bell_hammer`) built in `render3d/arena.py`, tracked to the wrestler's live `RightHand` bone via `sim_bridge.py` with swing animations in `prototype.py`, plus a 3D ringside broadcast announce desk (intact & smashed states) along the unobstructed right-side aisle.
- Done (16.2): `prototype.is_gassed()` aligned to `<= 22%` stamina (matching `hud3d` `GASSED!`) and wired into movement speed (`0.78x`, no sprint), lock-up push (`0.76x`), and opponent throw/strike reversal windows (`1.35x` in `prototype.py` & `match_action.py`).
- Done (16.3): Tuned `CLASSIC` damage scaling (`feel_profile.py`), 3-act pin resilience & 2-count kick-out timing (`match_manager.py`), and played match star ratings (`match_rating.py`). 30-seed balance gate (`test_wrc5_balance_gate.py`): 4.29 game min avg, 4.37 near-falls, 3.83 finishers, 6.30 reversals, 17.8 distinct moves.
- Done (16.4): Added disk-cached portraits to Federation Calendar rivalry tiles and raised `"MONDAY NIGHT WRESTLING"` Titantron header clear of wrestler heads (`exhibition3d.py`, `studio_ui.py`); completed `MATCH_NAMES` and added a compact 4–6 wrestler HUD strip for Elimination Chamber & multi-man modes (`hud3d.py`); rendered 3D `assets/ui3d/tile_settings.png` (`tools/make_menu_tiles.py`); scrubbed stale `Tables` copy (`career3d.py`, `career_depth.py`); updated single-ring WarGames subtitle.
- Gate: `tests/test_wrc16_gate.py` (registered in `run_all_gates.py`), updated `test_wrc5_balance_gate.py`, 34 refreshed visual baselines (`0 regressed`), and visual screenshot sign-off in `screenshots/wrc16/`.

## Done: WRC17 — Broadcast Audio Overhaul

- Done (17.1): Silent-booth broadcast mode (`voice_bank.USE_BAKED_TTS = False`) disables baked Windows SAPI/AI speech so commentary and ring announcements display cleanly as lower-third broadcast tickers (while preserving optional human-recorded `voice_override/` WAV support). Updated `test_wrc9_broadcast_gate.py` and `test_wrc10_audio_gate.py`.
- Done (17.2): Expanded all 34 commentary events in `src/commentary.py` to 6–8 non-repeating variations each (including alignment-aware heel/face color follow-ups), added common throw calls (`throw_suplex`, `throw_slam`, `throw_ddt`, `throw_strike_big`) wired in `match_manager.py`, and added situational psychology calls (`clock_milestone`, `second_finisher_kickout`, `gassed_warning`) wired in `main.py` & `match_manager.py`.
- Done (17.3): Baked 14 distinct entrance theme clusters (`theme_patriotic_rock`, `theme_gothic_bell`, `theme_monster_industrial`, `theme_hart_rock`, `theme_regal_brass`, `theme_neon_glam`, `theme_warrior_thrash`, `theme_heavy_metal`, `theme_sleaze_strut`, `theme_southern_brawl`, `theme_sinister_stalk`, `theme_honky_rockabilly`, `theme_tribal_drums`, `theme_latin_hero`) in `tools/bake_music.py`, mapped all 36 legends in `src/audio3d.py`, and added an anti-repeat guard for same-cluster matchups.
- Gate: `tests/test_wrc17_gate.py` (registered in `run_all_gates.py`), `test_wrc10_audio_gate.py` (peak mix 0.820 CLASSIC / 0.922 ORIGINAL), and `test_wrc9_broadcast_gate.py` all green (0 TTS voices, 3.1% commentary duplicate rate over 32 live match lines).

## Done: WRC18 — Combat Feel, Dojo & Close-Up Polish

- Done (18.1): Added `SETTINGS > LOCK-UP: MASH / TIMING` (`src/settings3d.py`, `src/prototype.py`) offering a *Fire Pro*-style single timed press in the gold leverage sweet spot (`0.48–0.78 s`) alongside Classic Mash, with a dedicated sweeping gold timing bar in `src/render3d/hud3d.py`.
- Done (18.2): Built the interactive 6-drill Wrestling Dojo (`src/dojo3d.py`: strike combo, lock-up win, guard reversal, Guard+Stick evade, crawling cover, pin kick-out needle) reachable from the Title Screen (`DOJO` tile with rendered 3D `assets/ui3d/tile_dojo.png`), complete with live HUD progress checklist and `TAB` skip.
- Done (18.3): Fixed close-up clipping/alignment on `Stone Cold Stunner` (`src/render3d/choreo.py`: victim cleanly behind shoulder facing same direction), `Pin Cover` (`src/render3d/move_poses.py` + `tools/visual_regression.py`: perpendicular lateral chest press), and `Sharpshooter` (both hands clamped onto crossed ankles); added `_retarget_legs()` in `src/render3d/poses.py` fixing the referee's ~10%-short run/walk legs (`0.000%` error); swapped uniform menu boxing stances for legend-specific signature entrance poses in `render_heroes()` and refreshed `assets/ui3d/tile_roster.png`.
- Gate: `tests/test_wrc18_gate.py` (registered in `run_all_gates.py`), 34 refreshed visual baselines (`0 regressed`), RC12/controls/2K UI gates green, and visual screenshot sign-off in `screenshots/wrc18/` & `screenshots/3d/regression/`.

## Done: WRC19 — Arena Spectacle & Living Career

- Done (19.1): Built the circular 16-sided steel Elimination Chamber dome, grated ringside deck, and 4 translucent corner plexiglass pods (`src/render3d/arena.py`, `src/render3d/renderer.py` translucent pass with line-of-sight cutaway), wired `cage="chamber"` and live waiting pod entrants in `src/render3d/sim_bridge.py` + `src/multiman3d.py` (`pod_index` release), and re-rendered `assets/ui3d/tile_elimination_chamber.png`.
- Done (19.2): Added a wide-screen backlit Titantron video header with flanking stage light towers (`build_entrance_set()`), overhead suspended lighting truss (`build_lighting_truss()`), soft additive volumetric spotlight cones (`build_volumetric_beams()`), muted 1990s arena crowd apparel tones (`crowd.py` + `CROWD_FRAG`), and 55 animated waving fan signs (`SIGN_VERT`/`SIGN_FRAG`). Also calibrated `feel.py` crowd-pop impact threshold for CLASSIC pacing.
- Done (19.3): Rendered all 5 hireable Career managers (`ELIZABETH`, `JIMMY_HART`, `HEENAN`, `MR_FUJI`, `PAUL_BEARER`) as live 3D ringside actors (`sim_bridge.py`, `career3d.py`) reacting to pins, finishers, and victories (plus Jimmy Hart's megaphone and Paul Bearer's golden urn props); expanded `CAREER_DILEMMAS` from 5 to 16; added choice-driven mid-arc storyline crossroads (`STORY_DILEMMAS` / `story_dilemma()` / `apply_story_choice()`) to `src/career_depth.py`.
- Gate: `tests/test_wrc19_gate.py` (registered in `run_all_gates.py`) + 8/8 regression gates green (including `test_wrc8_occlusion_gate` Chamber `0.29% <= 0.5%`, `test_wrc8_crowd_gate`, `test_wrc8_visual_baselines_gate`, `test_wrc12_gate`, `test_career3d_gate`); 1080p HIGH 60 fps budget held (`singles` p95 `9.52 ms`, `chamber` p95 `13.16 ms`); visual sign-off in `screenshots/wrc19/` and 34 refreshed baselines (`0 regressed`).

## Done: WRC20 — Creator Suite & Architecture Health

- Done (20.1): Upgraded `src/render3d/attire.py` (disjoint `trim_mask()` + tightened tanned-shadow `skin_mask()` + two-tone `recolor_array`/`recolor_surface`), `src/caw3d.py`, `src/roster_store.py`, `src/render3d/entrance3d.py`, `src/audio3d.py`, `src/render3d/live_rig.py`, and `src/ui3d/roster_editor.py` to support **two-tone gear colors** (`PRIMARY GEAR` + `TRIM / BOOTS`), **custom moveset style**, **35-move finisher animation picker**, and **12 entrance poses + 14 baked entrance themes**, all round-tripping through `.wrestler.json` export/import with live two-tone 3D rig & portrait previews.
- Done (20.2): Extracted `src/ui3d/title_screen.py` (658 lines), `src/ui3d/match_setup.py` (817 lines), and `src/ui3d/match_loop.py` (72 lines) cleanly from `src/exhibition3d.py` (down to 4,794 lines with full backwards-compatible re-exports); optimized the leg-realism hot path & vectorized Z-only grounding in `src/render3d/live_rig.py` (`bone_mats = 0.377 ms/body`) plus cached `renderer._props_vao()` when unchanged; updated `EmpireProWrestling.spec` hiddenimports (`dojo3d`, `roster_store`, etc.).
- Gate: `tests/test_wrc20_gate.py` (registered in `run_all_gates.py`), `test_wrc14_perf_gate.py` (1080p HIGH 60 fps held across `singles` 163.6 fps, `tag` 128.2 fps, `fatal4` p95 16.18 ms, `survivor` p95 12.39 ms, live window & load budgets), `test_wrc13_roster_gate.py`, `test_leg_realism_gate.py`, `test_wrc6_foot_lock_gate.py`, `test_wrc5_rules_gate.py`, `test_wrc5_balance_gate.py`, and `test_wrc15_release_gate.py` all green; visual sign-off in `screenshots/wrc20/wrc20_caw_editor.png`.

## Done: WRC21 — Movement & Animation Realism Overhaul

- Done (21.1): Added distinct weight-class locomotion profiles (`cruiser` / `heavy` / `super_heavy`) in `src/render3d/style.py` (`turn_tau`, `step_dur`, `bank_gain`, `brake_gain`) coupled to tighter foot-initiated stance pivots (`STEP_TRIGGER_RAD = 20°`, weight-scaled `plant_feet` `step_dur`); added biomechanical heel-strike → flat-plant → terminal-stance ball push-off foot roll in `src/render3d/footwork.py` (`lock_feet` + `sidestep` push-off roll); replaced the hard walk/sidestep diagonal cutoff with smooth hysteresis & hierarchical cross-blending (`0.80..1.45` lateral ratio); sharpened ball-of-foot backpedaling, bent-knee braking stride compression, and weight-scaled lateral turn banking with clean state-entry derivative resets.
- Done (21.2): Added load-bearing lift physics in `src/render3d/grapple_library.py` (`evaluate_grapple_pair` drops attacker hips & compresses/widens knees under heavy overhead lifts with subtle muscular exertion sway + alive mid-air victim struggle and gravity sag); upgraded `evaluate_submission_pair` (deep staggered wide-braced Bret Hart Sharpshooter and Boston Crab squats) and `_live_pin` in `src/render3d/sim_bridge.py` (hooked near leg + wide active mat-bracing legs).
- Done (21.3): Added anatomical scapulohumeral clavicle elevation in `src/render3d/live_rig.py` (`_bone_mats` raises `LeftShoulder`/`RightShoulder` as arms lift overhead); added single-leg kick pelvic obliquity & support-knee compression (`feel.pelvic_kick_dynamics`) and lateral strike spine-twist recoil follow-through (`feel.live_recoil`); added momentum-carrying knockdown shoulder-roll landings (`recovery.knockdown_roll` wired in `sim_bridge.py`) and deeper fatigue-scaled chest breathing heave in `src/render3d/alive.py`.
- Gate: `tests/test_wrc21_gate.py` (registered in `run_all_gates.py`), `test_leg_realism_gate.py` (28,656 leg-frames, 0.00 knee/hip/tibia/ankle faults), `test_wrc6_foot_lock_gate.py` (hbk `0.74 in` / bret `0.75 in` / vader `1.90 in`), `test_wrc6_walk_gait_gate.py`, `test_wrc6_blend_gate.py` (`17.9 pops/1k`, `1.46 big/1k`), `test_wrc6_contact_gate.py` (`980/980 <= 3 cm`), `test_wrc6_hand_shape_gate.py`, `test_human_movement_audit_gate.py` (7/7), `test_p0_movement_realism_gate.py` (10/10), `test_wrc8_visual_baselines_gate.py`, and 1080p HIGH `test_wrc14_perf_gate.py` (`singles` 151.1 fps / p95 `10.00 ms`, `tag` 105.8 fps, `fatal4` p95 `15.85 ms`, `survivor` p95 `13.81 ms`, load & live window budgets) all green; visual close-up sign-off completed in `screenshots/wrc21/`.

## Done: WRC22 — The Arcade App's Game Modes, in 3D

- Done: the Title Ladder is the arcade app's (35 opponents with today's roster, Steel Cage on its rotation, Hogan last), with a scrolling hub.
- Done: ROYAL RUMBLE on the title screen: 1–4 players, all starting in the ring, P3 and P4 on controllers.
- Not checked: real controllers; three- and four-player input was tested with virtual ones.

## Done: WRC23 — Human Timing, from Fire Pro D and WWF Attitude

- Done: the study of both games is `docs/DREAMCAST_BEST_PRACTICES.md`.
- Done: in every 3D match type and both feels, strikes land at full speed, throws take time by weight, knockdowns and get-ups last longer, moves cost breath and worn men get up groggy.
- Fixed: throws used the 2D game's short down time in every 3D mode; running boots passed the man; a CPU heel could get disqualified in 9 seconds.
- Changed: early in a match, Classic's strong moves are blocked or reversed more often (`FLOOR` strong 0.86 to 0.76).
- Not checked: nobody has played it by hand yet.

## Done: WRC24 — Joints

- Done: elbows fold only on their hinge, in matches and paired moves; `tools/joint_audit.py` measures the whole upper body and `tests/test_wrc24_gate.py` holds it.

## Done: WRC25 — Contact

- Done: each hand of a lifter keeps its own side and his head stays clear of the man he lifts; a whipped man is drawn once; blends between moves jump less (`tools/head_clearance.py`, `tools/blend_audit.py`, `tests/test_wrc25_gate.py`).
- Fixed after its commit: the smoothed stride made a super-heavy's boots slide on a run-up; a runner's stride follows his speed at once.

## Done: WRC26 — Moves

- Done: Eye Rake and Chokehold are animated; X throws a groggy man at once and catches a whipped one, by archetype and stick; all 36 wrestlers have a kit (`tests/test_wrc26_gate.py`).

## Done: WRC27 — Mocap

- Done: captured back bumps, seven more get-ups, and captured body motion in seven strikes (`tests/test_wrc27_gate.py`). `tools/mocap_import.py` reads the gzipped BVH trials in `tools/mocap_cmu/`; `--trunks` rebuilds the strikes' curves.
- Open: face-first falls, uppercuts and chops are still hand-made (no usable recordings found).

## Known gaps

- Gates that still fail, all older than WRC23: difficulty_tools, wrc7_ai_bench, wrc8_ref_count, chain_wrestling, render3d_phase2, render3d_phase10. wrc14_perf and wrc19 are borderline on frame time, and wrc11_bots is intermittent. Details under WRC23 in `docs/BACKLOG.md`.

- The figure actor's run (now used only by the referee) has legs about 10% short: the clip is not retargeted to the figure's bone lengths. It dates from before WRC6; the check was dropped from `test_active_roster_gate` in WRC13.

- Weapons pulled from under the apron have no prop in the wrestler's hand (WRC8); CPUs pull them only in no-DQ matches.
- HUD mugshots need the untracked `build/arcade2d` folder (WRC13).
- Match length (WRC5): most match types average about 2 game minutes; the Chamber HUD shows only the first two wrestlers.
- Crash reports go to `crash_report.log` in the user data folder (the checkout in development).

## Done: WRC28 — Look fixes from play

- Done: the cage is drawn whole in every cage match (no thinning in front of the wrestlers), with the same bars on all four walls of the steel cage.
- Done: raised arms no longer pull the ribs out like a parachute; checked on all 39 rigs (`tests/test_wrc28_gate.py`).

## Done: WRC29 — TV camera

- Done: a second camera angle, 18°, on F8 and in the pause menu (CLASSIC, 40°, stays the default); near stands cleared and the far crowd dimmed in it; the referee works from the far side in both views (`tests/test_wrc29_gate.py`).

## Done: WRC37 — The arcade's own music

Matches play WrestleFest's own tunes, whole and in the arcade's order, with its closing tune at the end of the
clock (`tools/bake_arcade_music.py`, `tests/test_wrc37_gate.py`). Next, proposed: WRC38, more frames for the
referee and the moves. Details: `docs/BACKLOG.md`.

## Done: WRC36 — A full body run

A new run from the push off the mat to the arms (`src/render3d/run_gait.py`), a real rope hit, and clotheslines and spears thrown in stride. Gate: `tests/test_wrc36_gate.py`. Known: the running big boot still slides on its standing leg.

## Done: WRC35 — Walking from the hips

A real stride in every direction: hips turned into the way he goes, chest and eyes on his man, knees that
straighten, the planted boot pinned (`src/render3d/gait.py`, `tests/test_wrc35_gate.py`). Details: `docs/BACKLOG.md`.

## Done: WRC34 — Music, entrances and the big screen

Quiet rock under matches (Settings > MATCH MUSIC), 30 second entrances with every boot planted from the
curtain to the corner, the player's own song and big-screen picture for each wrestler (Roster screen, or the
`music/` and `titantron/` folders beside the saves), and a live titantron. Details: `docs/BACKLOG.md`.

## Done: WRC33 — Out of the cage, and three moves of their own

- Cage: a real climb up the bars, over the top and down to the floor to win; CAGE ESCAPE switch in the match setup.
- Superplex, Full Nelson Slam and Hair-Pull Mat Slam have their own animations and come up in matches (`tests/test_wrc33_gate.py`).

## Done: WRC31–WRC32 — Fewer counters and a natural match flow

- Strikes reach a man who is up and step in; the CPU on Normal counters rarely.
- A few set-up moves that keep a man on his feet, then a big move, then the other man fights back (`src/match_flow.py`).
- About 7 falls a minute instead of 9, a slower walk, more circling; levels retuned.
- The WRC30.4b frame-time gates pass on an idle PC.
- Open: Hard is still out of reach for a casual test player.

## Done: WRC30 — Moves match their names, fairer levels

- Done: eleven throws and the Camel Clutch have their own animation, so the move shown is the move announced.
- Done: Normal is an even fight for a casual player; the referee gets to the pin; the dropkick no longer over-bends the back; a four-man scene is built 28 % faster.
- WRC30.4b: the three frame-time gates passed on an idle PC (2026-12-22).

## Done: WRC45 — Through the ropes, and ropes that touch

- Men climb, step and slide through the ropes as a person can, in matches, tags and entrances (`src/ring_cross.py`, `src/render3d/rope_cross.py`).
- The ropes bend round the bodies and keep them in the ring (`src/render3d/rope_contact.py`, `tests/test_wrc45_gate.py`).

## Done: WRC44 — Hands that close, and a crowd of real people

- Fingers and thumbs bend at their joints into grips and fists (`src/render3d/hands.py`; run `tools/bake_hands.py` before a build).
- The fans have faces, clothes of their own, folding chairs and lettered signs (`tools/bake_crowd_atlas.py`, `src/render3d/crowd.py`, `tests/test_wrc44_gate.py`).

## Done: WRC43 — A real ring, and the wrestlers' own surface detail

- Steel posts, turnbuckles, stitched pads with each promotion's logo, and tape-wound ropes (`src/render3d/ring_hardware.py`, `ropes.py`); the ropes behave as before.
- The wrestlers are lit with the normal and roughness maps from their source models, as the boxing game does (`tools/extract_skin_maps.py`, `build/live/<id>_surf.png`). Anvil, IRS and the referee have none.

## Done: WRC42 — The referee's jolts, the entrance hitches

- He stops without a boot jumping across. Entrances have no late frames: the save folder is probed once, not every frame, and textures load a little at a time (`tests/test_wrc42_gate.py`).

## Done: WRC41 — Nobody lies like a statue

- Men waiting on the mat for a flying move, or standing or held in one, react instead of freezing (up to 1.8 s before, 0.40 s now; `src/render3d/key_beats.py`, gated in `tests/test_wrc38_moves_gate.py`).

## Done: WRC40 — Four-man frame time

- About 2 ms less processor time on the slowest four-man frames, with nothing drawn differently (`src/render3d/fastmath.py`, `tests/test_wrc40_gate.py`).
- The game asks Windows for full speed (`src/cpu_speed.py`); without it Windows could slow it down as background work, and four-man matches dropped frames.
- The first entrance no longer freezes: the referee's texture is loaded in the menus.

## Done: WRC39 — Comebacks, and no slow motion

- Finishers run at full speed and are not replayed. A man who takes a beating makes a comeback (`src/match_flow.py`, `tests/test_wrc39_gate.py`); CPUs do too, on every level.
- Tag matches: a CPU partner is good for about three saves, and everyone takes 1.25x damage. A CPU no longer runs the ropes for ever past a man standing still.

## In progress: WRC38 — More frames: the referee, then the moves

- Done (38.1, 38.2): the referee walks, runs, falls and gets up with the wrestlers' movement system, and the rope break, warning, count-out, submission check and raised hand are drawn (`src/render3d/ref_body.py`, `tests/test_wrc38_gate.py`).
- Open: his worst single jolts (setting off, the fall) are over the 6 in/frame² target; he costs about 0.9 ms more a frame. Frame-time gates are close to the 16.67 ms budget: `wrc14_perf` last passed, `wrc19` comes and goes with the PC's load.
- Done (38.3): steps, trailing limbs, breath, strain and settle between the key poses of all 61 paired moves (`src/render3d/move_body.py`, `tests/test_wrc38_moves_gate.py`).
- Done (38.4, finishers): hand-posed beats in the 24 sparsest finishers, no wait over 0.39 s for a new pose (`src/render3d/key_beats.py`).
- Done (38.4, other moves): the same for the 26 other moves with a gap over 0.4 s; the gate now covers all 61.
- Open (38.4): the aim of about 0.25 s; the longest gaps are 0.26 to 0.39 s. WRC41 measures stillness on the models instead.
