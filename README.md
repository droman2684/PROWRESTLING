# Empire Sports Pro Wrestling (3D)

A 3D pro wrestling game in Python, on pygame-ce and moderngl. Wrestlers are skinned 3D rigs drawn on the GPU in a broadcast-style arena. The 3D game is the official version; the older 2D, HD-2D and WrestleFest-arcade variants are archived.

Version: **1.9.0** (from `src/version.py`). The work toward 2.0 is tracked in the Claude Doc "Wrestling 3D — AAA RC Plan" (WRC1–WRC15). See `STATUS.md` for where things stand.

## What's in it

- **36 wrestlers** with live 3D models, plus a referee (`build/live`).
- **Exhibition** with 10 match types: Regular, Tag Team, Royal Rumble, Steel Cage, Ladder, No DQ / Extreme, Last Man Standing, Falls Count Anywhere, Tables and Hell in a Cell.
- **Career Mode**: a created rookie or one of the 36 legends, through a 12-PPV calendar to the Hall of Fame.
- **Title Ladder**: climb the ranks to a title shot.
- **Federation**: book weekly TV and 12 PPVs, with titles and ratings.
- Entrances, instant replay, a broadcast HUD and a text commentary ticker.

Feature claims from the AAA-1 to AAA-7 and CM-1 to CM-6 commits are still being checked by play (WRC3); STATUS.md lists what is verified.

## Run it (Windows)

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

Defaults come from `src/sim_core.py`; rebinding is in the game's settings.

## Building

```powershell
.\.venv\Scripts\pyinstaller EmpireProWrestling.spec
```

The spec stamps the version from `src/version.py` into the exe. The output is a onedir folder in `dist/EmpireProWrestling`.

## Layout

- `src/exhibition3d.py` — the game's entry point (title, menus, the match loop).
- `src/render3d/` — renderer, rigs, animation, camera, HUD.
- `src/` — rules, AI, career, federation and shared code (some of it from the 2D game).
- `tests/` — gate scripts; `tests/run_all_gates.py` runs the listed set.
- `tools/` — asset pipelines (Blender export, baking) and checks.
- `docs/archive/` — older plans and reports, kept for history; they describe earlier states of the game.
