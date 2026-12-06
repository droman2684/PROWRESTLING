# Recommended Next Steps

All previously listed striking next steps (directional player bindings, southpaw `mirror_x`, 4 running strikes, custom `slap`/`club`/`body_hit` DSP audio cues, 3D contact `ImpactVFXManager`, guard-break & counter-hit tuning) AND the full 12-grapple + 4-submission + lock-up paired biomechanical overhaul + Grappling Lab are now implemented and verified.

Recommended future expansions:

1. **Export Additional Live 3D `.npz` Legends** (`macho`, `jake`, `bossman`, `sting`, `flair`, `michaels`) into `build/live/`, assign per-legend strike kits in [`strikes.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strikes.py), and run [`test_striking_mechanics_gate.py`](file:///D:/FrontPageSportsProWrestling/tests/test_striking_mechanics_gate.py) + [`test_grappling_mechanics_gate.py`](file:///D:/FrontPageSportsProWrestling/tests/test_grappling_mechanics_gate.py).
2. **Paired Reversal & Escape Branching Animations**: Author dedicated mid-grapple counter animations (e.g., suplex-blocked-into-hip-toss, powerbomb-reversed-into-back-body-drop, sleeper-elbow-break) triggered cleanly when `sim_grapple.roll_success()` flips to a reversal.
3. **Top-Rope & Corner Paired Moves in `grapple_library.py`**: Upgrade `SUPERPLEX`, `CORNER 10-PUNCH`, `STINGER SPLASH`, and `FROG SPLASH` / `FLYING ELBOW` onto the same Surface-Socket IK & mesh-flush floor clamping architecture.
4. **Tag-Team Double-Team Paired Moves**: Extend `grapple_library.py` to 3-actor choreography (`HART ATTACK`, `DOUBLE CLOTHESLINE`, `DOOMSDAY DEVICE`) using multi-attacker surface sockets on a shared victim rig.
5. **Interactive Playtest Feel Pass**: Spend live play sessions in [`play3d.py`](file:///D:/FrontPageSportsProWrestling/src/play3d.py), [`launch_striking_lab.bat`](file:///D:/FrontPageSportsProWrestling/launch_striking_lab.bat), and [`launch_grappling_lab.bat`](file:///D:/FrontPageSportsProWrestling/launch_grappling_lab.bat) to fine-tune directional stick deadzones, camera zoom-kick intensity, and match pacing.
