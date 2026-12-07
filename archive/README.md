# Archive

On 2026-12-07 the **3D version** (`src/exhibition3d.py`, built by `EmpireProWrestling.spec`,
launched by `launch_game.bat` / `launch_exhibition_3d.bat`) became the official game.
The other variants were moved here unchanged so they can be restored with `git mv` if needed.
Nothing in here is imported by the 3D game.

| Folder | What it was |
|---|---|
| `src/exhibition_2d.py`, `src/arcade2d/` | Pure 2D HD "WrestleFest Arcade" edition (`FPSPW_PURE_2D=1`) |
| `src/exhibition_hd2d.py`, `src/hybrid_hd2d_demo.py` | Standalone Hybrid HD-2D edition (the F6 HD-2D toggle inside the 3D game is kept) |
| `src/wfest/`, `src/wfest_standalone.py`, `tools/wfest/` | ROM-driven WrestleFest arcade player |
| `src/wrestlefest2d_*.py`, `src/firepro2d_proto.py` | 2D prototypes |
| `src/demo3d.py` | Phase 1 3D spike |
| `launchers/` | Launchers for the above, plus the classic 2D `main.py` launchers (`start.bat`, `launch_silent.vbs`, `launch_game_classic2d.bat`) |
| `specs/` | PyInstaller specs for the 2D, HD-2D and WrestleFest builds |
| `tools/` | 2D bake scripts and the WrestleFest ROM tools |
| `tests/` | Gates that only covered archived code (2D arcade, HD-2D demo, WrestleFest) |
| `roms/` | Original ROM dumps (git-ignored, never distribute) |

`src/main.py` and `src/prototype.py` were **not** archived: the 3D game still imports
helpers and the match engine from them. Only the classic 2D entry points were retired.
