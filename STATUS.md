# Status

Version 1.9.0 · branch `3d-overhaul` · updated 2026-12-08

The plan is the Claude Doc "Wrestling 3D — AAA RC Plan" (WRC1–WRC15; there is no WRC4, since IP clean-up was dropped because the game is for personal use). Tick tasks there and put task IDs (for example WRC5.2) in commit messages.

## Done: WRC1 — Repo safety and one source of truth

- Done: the 3D rigs (`build/live`, without its rebuildable `cache/`), the 49 pose files and `EmpireProWrestling.spec` are tracked, with the rigs and poses in Git LFS.
- Done: one version string in `src/version.py`, used by the window title, crash reports and the exe's file properties.
- Done: a new README, this STATUS and CLAUDE.md; 44 older root docs are now in `docs/archive/root_2026-12/`.
- Done: stale 2D, HD-2D and WrestleFest builds removed from `dist/`; branch and LFS files pushed to the GitHub remote as the off-machine backup.
- Gate: a fresh clone passed `src/exhibition3d.py --smoke-match` and rendered a live match.

## Next: WRC2 — Green gates

## The game today (survey of 2026-12-08)

| Thing | Count | Where |
| --- | --- | --- |
| Wrestlers with 3D models | 36, plus a referee and 2 test harness rigs | `build/live` |
| Roster entries | 63 in `roster.FULL_ROSTER`; 5 in `assets/roster_active.json` | `src/roster.py` |
| Exhibition match types | 10 | `MATCH_TYPES` in `src/exhibition3d.py` |
| Title-screen modes | Exhibition, Career Mode, Title Ladder, Federation | `TITLE_TILES` in `src/exhibition3d.py` |

## Not verified yet (WRC3)

The AAA-1 to AAA-7 and CM-1 to CM-6 commits describe more than has been checked by play: 2P co-op, multi-man modes (Triple Threat, Fatal 4-Way, Chamber, Survivor Series, WarGames, KOTR), the modular UI and the full Career and Federation loops. Treat them as unverified until WRC3's truth table marks them.

## Known gaps

- Test gates: `tests/run_all_gates.py` lists 49 of 89 gates and stops at the first failure; many older gates fail (WRC2).
- Two pin and kick-out systems run at once (WRC5).
- No frame-rate measurements exist (WRC2, WRC14).
- The browser front office (`src/web_app.py`) and `src/claude_booker.py` (which needs a local `claude` CLI) are a second UI shell (WRC12).
- Crash reports go to `crash_report.log` in the user data folder (the checkout in development).
