# Notes for Claude

- **The game is the 3D version:** `src/exhibition3d.py` is the entry point, launched by `launch_exhibition_3d.bat`. The 2D, HD-2D and WrestleFest-arcade variants are archived; don't extend them.
- **The official active backlog is `docs/BACKLOG.md`** (Post-2.0 RC Roadmap: `WRC16`–`WRC20`). All conversations should direct back to `docs/BACKLOG.md` and follow its RC priority order unless the user explicitly overrides it. The prior v2.0.0 plan (`WRC1`–`WRC15`, no `WRC4`) is complete. Tick checkboxes in `docs/BACKLOG.md` when a task lands, add a "Done …" note under the RC's Gate line, put task IDs (e.g. `WRC16.1`) in commit messages, and keep `STATUS.md` current.
- **The game is for personal use.** Real wrestler names and the existing audio stay; don't spend effort on IP clean-up.
- **Python:** use `.venv\Scripts\python.exe` (Python 3.13, pygame-ce 2.5.8, moderngl 5.13).
- **Version:** `src/version.py` is the only version string.
- **Assets:** `build/live` (rigs) and `build/sprites/*_poses.json` are in Git LFS. The rest of `build/` is ignored and mostly from the archived variants. `build/live/cache/` is rebuilt by the game.
- **Docs:** `docs/archive/` holds older plans and reports that describe earlier states; don't treat them as current.
- **Saves and settings** (`*_save.json`, `game_settings.json`, `controls.json`, `match_records.json`) are local and git-ignored; don't commit them, and don't overwrite the user's copies in tests.
- **Git:** commit locally; never push without asking. The remote is `origin` on GitHub.
- **Before calling graphics work done,** look at a screenshot of it.
