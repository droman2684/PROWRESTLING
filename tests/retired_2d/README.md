# Retired gates (WRC2.1)

These gates test the archived 2D game: 2D sprite sheets (`sprite_32bit`, `*_firepro.png`), the
16-frame move packs, the Genesis-style 2D moveset, the 2D menus and career, and the base engine run
without the 3D rules (`prototype.install()`). They were retired on 2026-12-08 when the gate list was
curated for the 3D game; most failed because the 2D assets and expectations have moved on (for
example `ted_dibiase_firepro.png` and `tatanka_firepro.png` no longer exist).

`test_render3d_rc8_rc9_gate.py` checked the MakeHuman proxy bodies in `assets/models3d`; every
wrestler now uses a live rig from `build/live`, so it was retired too.

They are kept for history and are not run by `tests/run_all_gates.py`. The 3D game is covered by the
gates listed there and by `tools/match_harness.py`.

`test_render3d_rc1_rc2_gate.py` (retired in WRC13) checked body collision and foot grounding of the
figure actors, the fallback for wrestlers without a 3D model. WRC13 made the roster one source
(`roster.game_ids()`): every wrestler has a live rig, created wrestlers wear a legend's rig, and a stored
legend asked for gets a roster stand-in, so the fallback no longer draws wrestlers.
`test_active_roster_gate` and `test_wrc13_roster_gate` check that every roster wrestler resolves to a rig.
Live-rig contact and grounding are covered by the WRC6 gates.
