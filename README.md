# Front Page Sports: Pro Wrestling

A 32-bit arcade pro wrestling game built with Python and `pygame-ce`, combining classic Golden Era / Attitude Era presentation (*WWF WrestleFest* & *WWF Royal Rumble* Genesis feel) with a deterministic 60 Hz combat engine, 25 playable wrestling legends, 12 match modes, and a full Season Career Mode.

## Highlights

- **25 Playable Legends** across Cruiser, Heavyweight, and Super-Heavyweight classes, each with custom 32-bit sprite sheets, weight-class move gating, Babyface / Heel / Tweener alignments, signature taunts, legend comeback traits, and finishers.
- **12 Match Modes & 11 Classic Arenas:** Singles, Championship Career, Training Ring, Tag Team (1P+CPU, 2P Co-Op, 2P Versus), Steel Cage, Ladder Match, 25-Legend Royal Rumble, No DQ, Triple Threat, Fatal 4-Way, 6-Man Brawl, Survival Gauntlet, King of the Ring (8/16-Man), and Book-Your-Own-PPV Show Mode.
- **4-Tier Synchronized Front Grapple Engine (60 Hz):** Low / Medium / High / Critical opponent-damage tiers (CLASSIC universal or SIGNATURE per-legend kits), Rear Waistlock grapples, 3-Zone Limb Wear (`Head` / `Torso` / `Legs`), Heel Dirty Pins & Ref-Watched Foul DQs, and Ring-General AI.
- **Season Career Mode (`v1.0`):**
  - 3 persistent Career Save Slots across WWF Intercontinental, World Heavyweight, and Tag Team Championship ladders (Triple Crown!)
  - 12-Show Road to WrestleMania TV-to-Big-4 PPV calendar with custom stipulations
  - 5-Star Match Rating economy driving Overness (`0–100`), Purse (`$`), Wear & Tear, and 5 unlockable Ringside Managers/Valets
  - Weekly Backstage / Promo decisions, 3-Act Nemesis Feuds, Create-a-Legend Studio, and an In-Game 3-Tab Hall of Fame Viewer
- **Broadcast Presentation:** Skippable PPV Match Cards & Ring Entrances, reactive 2-man play-by-play commentary, live ringside commentators & camera flashes across all 11 arenas, 12-pose Referee, and slow-motion Instant Replay.

## Quick Start (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\launch_game.bat
```

Or run directly:

```powershell
.\.venv\Scripts\python.exe src\main.py
```

## Controls (Default)

| Action | Keyboard (P1) | Gamepad |
|---|---|---|
| Move | `W A S D` / Arrows | Left Stick / D-Pad |
| Punch / Pick Up | `Z` / `J` | `A` |
| Kick / Ground Strike | `X` / `K` | `B` |
| Grapple / Pin / Weapon | `C` / `L` | `X` |
| Run / Turnbuckle / Dive | `V` / `I` | `Y` |
| Block / Guard / Reverse | `Left Shift` | `LT` |
| Ring Exit / Tag / Apron | `E` | `LB` |
| Finisher (100% Momentum) | `Q` / `Space` | `RB` |
| Signature Taunt | `T` | `RT` / `Select` |
| Pause / Options | `P` / `Esc` | `Start` |

All keyboard and gamepad bindings can be customized live from **Options → Controls & Key Remap**.

## Automated Verification

```powershell
.\.venv\Scripts\python.exe tests\test_sprint1_unlocks_gate.py
.\.venv\Scripts\python.exe tests\test_sprint2_personality_ai_gate.py
.\.venv\Scripts\python.exe tests\test_sprint3_season_animation_gate.py
```
