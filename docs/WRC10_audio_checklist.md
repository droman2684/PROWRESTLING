# WRC10 audio playtest checklist

Each item is checked by `tests/test_wrc10_audio_gate.py` (muted: SDL_AUDIODRIVER=dummy; the mix is
summed offline from the sounds and channel volumes the game sets, not heard).

| # | Check | How |
| --- | --- | --- |
| 1 | Every entrance theme and the original title, menu and victory music exist, are 16-bit mono, not silent, peak at most 0.95 and carry no DC offset | `tools/bake_music.py` output read back |
| 2 | MENU MUSIC: CLASSIC plays the WrestleFest pack; ORIGINAL plays the baked tracks; every music scene resolves to a file that exists | `audio3d._music_path` for each scene and style |
| 3 | Every sound in the procedural bank and the pack loads, is not silent and does not clip (peak below full scale) | the live `SoundBank.sounds` |
| 4 | Impacts layer by weight: a heavier move adds more layers (body thud, ring rattle), and a heavier body plays them louder | `sfx.play` on slam, slam_heavy, slam_finisher with each weight class; telemetry |
| 5 | The crowd builds: a second near-fall lifts the crowd more than the first; the count swells 1-2; a finisher pops; a comeback pops | `crowd3d.CrowdMood` on a scripted match |
| 6 | The mixer: music, effects, crowd and commentary save and load, reach the live sound bank, scale the music and the commentary voice, and keep the player's other settings | `audio_mix` against a temporary settings file |
| 7 | No clipping at full mix: every slider at 100 %, the crowd at its loudest, a finisher with all its layers, the crowd pop, the bell, a commentary line and the victory music all at once stay under full scale | offline sum of the recorded channel plays |
