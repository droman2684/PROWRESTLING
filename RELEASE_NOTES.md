# Empire Sports Pro Wrestling 2.0.0

Released 2026-12-12. The first release of the 3D game since it replaced the 2D, HD-2D and WrestleFest-arcade versions, all now archived. 2.0 is the end of the AAA RC plan (WRC1 to WRC15; WRC4, IP clean-up, was dropped because the game is for personal use).

## Install

Unzip `EmpireProWrestling-2.0.0-win64.zip` and run `Install.bat`.
- It installs for your Windows user, with no admin rights, to `%LOCALAPPDATA%\EmpireProWrestling`, and adds Start-menu and desktop shortcuts.
- `install.ps1 -Dest D:\Games\EPW` installs elsewhere.
- Installing over an older build keeps your saves and settings.
- `Uninstall.bat` in the install folder removes the game and keeps your saves.

It needs Windows 10 or 11 (64-bit) and an OpenGL 3.3 graphics card. The game is 428 MB installed.

## What's new since 1.0

**The game**
- 36 wrestlers with live 3D models, plus a referee, in a broadcast-style arena.
- 15 match types: Regular, Tag Team, Royal Rumble, Steel Cage, Ladder, No DQ, Last Man Standing, Falls Count Anywhere, Tables, Hell in a Cell, Triple Threat, Fatal 4-Way, Elimination Chamber, Survivor Series and WarGames. Custom rules add KO or Submission only, 2 out of 3 falls, Iron Man and finisher-start.
- Four modes: Exhibition, Career (a created rookie or a legend, through 12 PPVs to the Hall of Fame), Title Ladder and Federation (book weekly TV and PPVs against a rival show).
- 2P versus and co-op.

**Combat and AI (WRC5, WRC7)**
- One kick-out system.
- Authored reversals for every throw, signature and finisher.
- Five archetypes with their own top-rope, corner and ground moves.
- Rules checked by play: DQ, count-out, rope breaks, tags, eliminations and falls count anywhere.
- Retuned difficulty.
- CPU double-teams and saves in tag matches.
- Smarter multi-man targeting.
- Finishers saved for the right moment.

**Animation (WRC6)**
- Planted feet when walking and running, with turns off the ropes.
- 25 motion-captured clips with per-archetype posture.
- Hands that grip skin in every hold.
- Pops inside paired moves cut from 1527 to 30.

**Camera and rendering (WRC8)**
- Cage and Cell walls cut away in front of the wrestlers.
- The referee's count meets the mat.
- Ring light spills onto the crowd, and sections pop for big moves.

**Broadcast (WRC9, WRC10)**
- Voiced two-person commentary and a ring announcer.
- Entrance themes for each archetype.
- 8-second instant replays with five cameras and slow motion.
- A new nameplate HUD.
- Layered impact sounds, and a crowd that builds over a match.
- A Settings mixer.

**Controls and accessibility (WRC11)**
- Remap every move on keyboard and pad.
- Every menu works with the mouse.
- Pad rumble.
- Colour-blind modes, text and HUD size, and camera shake, flash and rumble settings.

**Career and Federation (WRC12)**
- One front office.
- A rules booker with feuds, rest and rotation.
- Contracts, morale, the rival show's ratings war, money in the bank and stories.
- Saves migrate between versions; a save from a newer game is refused.

**Roster (WRC13)**
- A roster editor: names, nicknames, alignment, finisher, attire colour and ratings.
- Create a wrestler on any of the 36 bodies, in your own attire.
- Import and export wrestlers.

**Performance and shipping (WRC14)**
- 60 fps at 1080p on an RTX 5060 in every match type: the 95th-percentile frame is 9–16 ms, the average 94–159 fps.
- Entrances no longer stall when the second man walks out.
- Settings > GRAPHICS: HIGH, or LOW (no MSAA, smaller shadows, the 3D scene at 720p, a lighter crowd). Integrated graphics start on LOW, and a card that refuses HIGH falls back to LOW rather than closing the game.
- The build is 428 MB, down from 1.7 GB.
- Cold start takes about 1.5 s, and a match loads in about 2 s.
- A per-user installer.

**Final QA (WRC15)**
- The rules scenarios pass at 6 seeds with 3 pairs of wrestlers.
- 20 CPU-vs-CPU matches in the game window, all decided, and a clean 10-year Federation soak.
- Saves from earlier 3D builds load.
- Every mode was played start to finish on a controller alone and on keyboard and mouse.
- Settings and saves now always live in the user data folder. Camera zoom and `controls.json` used to be read beside the program files.

## Known issues

- Weapons pulled from under the apron have no prop in the wrestler's hand; CPUs pull them only in no-DQ matches.
- Match length: Tables often ends in seconds; WarGames and Elimination Chamber usually end by cage escape. Most match types average about 2 game minutes.
- The referee's run has legs about 10% short.
- 2P on two pads is untested by a person (2P on keyboard, and one pad, are tested).
- The archived HYBRID HD-2D view (F6) is not in the release build.
