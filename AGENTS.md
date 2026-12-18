# Workspace Agent Rules — Empire Sports Pro Wrestling (3D)

## Official Backlog (Always Direct Here First)

- **The official active backlog is [`docs/BACKLOG.md`](docs/BACKLOG.md)** (Post-2.0 RC Roadmap: `WRC16`–`WRC20`, following the completed v2.0.0 `WRC1`–`WRC15` cycle).
- **In every conversation:** Before proposing features, planning work, or picking up the next task, read `docs/BACKLOG.md` and `STATUS.md` and anchor recommendations and execution to the prioritized RC order (`WRC16` → `WRC17` → `WRC18` → `WRC19` → `WRC20`), unless the user explicitly overrides priority.
- **Keep tracking current:** When landing work, tick the corresponding checkboxes in `docs/BACKLOG.md`, record a `Done ...` summary under that RC's Gate line, update `STATUS.md`, and include the task ID (e.g., `WRC16.1`) in commit messages.

## Project Essentials

- **The game is the 3D version:** `src/exhibition3d.py` is the entry point (`launch_exhibition_3d.bat`). Do not extend the archived 2D, HD-2D, or WrestleFest-arcade variants.
- **Personal use:** Real wrestler names and existing audio stay; do not spend effort on IP clean-up.
- **No AI/TTS voices:** Never add AI or synthesized TTS voice commentary/announcing; use clean silent-booth broadcast lower-third tickers (plus optional human-recorded WAVs in `voice_override/`).
- **Python runtime:** Use `.venv\Scripts\python.exe` (Python 3.13, pygame-ce 2.5.8, moderngl 5.13).
- **Version:** `src/version.py` is the single source of truth for the version string.
- **Docs hygiene:** `docs/archive/` holds retired plans and reports; never treat archived docs as current.
- **Saves & settings:** Local `*_save.json`, `game_settings.json`, `controls.json`, and `match_records.json` are git-ignored; never commit them or overwrite the user's copies in tests (use `FPSPW_USER_DIR` / temp folders).
- **Visual sign-off:** Before calling graphics, animation, or UI work done, inspect a rendered screenshot of it.
- **Git:** Commit locally; never push without asking.
