# Empire Sports Pro Wrestling (3D)

A 3D pro wrestling game in Python, on pygame-ce and moderngl. Wrestlers are skinned 3D rigs drawn on the GPU in a broadcast-style arena. The 3D game is the official version; the older 2D, HD-2D and WrestleFest-arcade variants are archived.

Version: **2.0.0** (from `src/version.py`), the end of the AAA RC plan (the Claude Doc "Wrestling 3D — AAA RC Plan", WRC1–WRC15). `RELEASE_NOTES.md` says what 2.0 brings; `STATUS.md` says where things stand.

## What's in it

- **36 wrestlers** with live 3D models, plus a referee (`build/live`).
- **Exhibition** with 14 match types: Regular, Tag Team, Royal Rumble, Steel Cage, Ladder, No DQ / Extreme, Last Man Standing, Falls Count Anywhere, Hell in a Cell, and on the MULTI-MAN page Triple Threat, Fatal 4-Way, Elimination Chamber, Survivor Series and WarGames; custom rules on top.
- **Career Mode**: a created rookie or one of the 36 legends, through a 12-PPV calendar to the Hall of Fame.
- **Title Ladder**: beat every other wrestler one-on-one, through rotating shows and Steel Cage matches, to dethrone Hulk Hogan; then defend the title.
- **Royal Rumble**: 1-4 players each pick a wrestler and start in the ring together, 10, 20 or 30 men. P1 and P2 can share the keyboard, so four players need two controllers.
- **Federation**: book weekly TV and 12 PPVs against a rival show, with titles, contracts, feuds and ratings.
- **Roster editor**: edit any wrestler, create your own on any of the 36 bodies, import and export them.
- Entrances with themes, voiced commentary and a ring announcer, instant replays, a broadcast HUD.
- Settings: audio mix, remappable keyboard and pad controls, accessibility, and GRAPHICS (HIGH / LOW).

## Install the release (Windows)

Unzip `EmpireProWrestling-2.0.0-win64.zip` and run `Install.bat`. It installs for your user (no admin rights) to `%LOCALAPPDATA%\EmpireProWrestling` with Start-menu and desktop shortcuts; `install.ps1 -Dest <folder>` installs elsewhere. Installing over an older build keeps saves and settings, and `Uninstall.bat` in the install folder removes the game but keeps them.

## Run it from source (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\launch_exhibition_3d.bat
```

Or directly: `.\.venv\Scripts\python.exe src\exhibition3d.py`.

The 3D rigs and pose files live in `build/live` and `build/sprites/*_poses.json`, stored with Git LFS. A fresh clone needs `git lfs install` before cloning, or `git lfs pull` after.

## Controls (default)

| Action | Keyboard (P1) | Pad button |
| --- | --- | --- |
| Move | W A S D / arrows | Left stick / D-pad |
| Strike (A) | Z / J | 0 |
| Kick (B) | X / K | 1 |
| Grapple (X) | C / G | 2 |
| Run (Y) | Y / Space | 3 |
| Guard / reverse | Left Shift / Q | — |
| Ring (ropes, corners) | E | 4 |
| Finisher | F | 5 |
| Taunt | T | 9 |
| Target | V | 8 |

Defaults come from `src/sim_core.py`; Settings > CONTROLS remaps them (saved in `controls.json`).

## Building the release

```powershell
.\.venv\Scripts\python.exe tools\package_release.py
```

It converts the rig textures to JPEG (`build/release_tex`), runs PyInstaller on `EmpireProWrestling.spec` (which stamps the version from `src/version.py` into the exe), fails if the app is 1 GB or more, and writes `dist/EmpireProWrestling-<version>-win64.zip` holding the app and the installer.

## Checks

- `tests/run_all_gates.py` runs every gate (4 at a time; timing gates alone at the end).
- `tools/frame_budget.py` (frame times per match type at 1080p), `tools/live_fps.py` (an entrance and match in the game window), `tools/load_budget.py` (cold start and match load, `--exe` for the build).
- `tools/long_runs.py` (20 CPU matches in the window and a 10-year Federation soak) and `tools/playtest.py` (every mode on pad and on keyboard and mouse) write their reports to `docs/qa/`.
- Saves and settings go to the user data folder: the checkout in development, the install folder in the release. `FPSPW_USER_DIR` points them elsewhere (the gates and tools use temp folders).

## Layout

- `src/exhibition3d.py` — the game's entry point (title, menus, the match loop).
- `src/render3d/` — renderer, rigs, animation, camera, HUD.
- `src/` — rules, AI, career, federation and shared code (some of it from the 2D game).
- `tests/` — gate scripts; `tests/run_all_gates.py` runs the listed set.
- `tools/` — asset pipelines (Blender export, baking) and checks.
- `docs/archive/` — older plans and reports, kept for history; they describe earlier states of the game.
