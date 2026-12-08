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
