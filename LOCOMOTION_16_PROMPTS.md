# 16-Frame Locomotion & Combat Sheet Prompts (Gemini / Google AI Studio — Free!)

The game engine (`src/sprite_32bit.py`, `v22`) now **automatically discovers** any `4×4` (16-frame) Locomotion or Combat sheet you drop into `D:\FrontPageSportsProWrestling\assets\` — **zero code changes required!**

The moment you save a file into `assets/` and launch the game, that legend's atlas automatically rebuilds with **8 true hand-drawn Walk frames + 8 true hand-drawn Run frames** (zero blur, zero bouncing, razor-sharp 32-bit arcade sprites!).

---

## How to Generate a Sheet (30 Seconds per Wrestler)

1. Open **Gemini** or **Google AI Studio** (`gemini-nano-banana-2.1` / Imagen).
2. **Attach/upload** that wrestler's existing base sheet from `D:\FrontPageSportsProWrestling\assets\` (e.g., `hulk_hogan_firepro.png`) as the **visual character reference**.
3. Copy-paste the **16-Frame Locomotion Prompt** below (replacing `[WRESTLER NAME & GEAR]` from the table).
4. Save the generated PNG straight into `D:\FrontPageSportsProWrestling\assets\` using the exact filename in the table (e.g., `hulk_hogan_loco16.png` or `hogan_loco16.png` — both work!).

---

## Master Prompt A: 4×4 16-Frame Locomotion Sheet (`*_loco16.png` — 8 Walk + 8 Run!)

> **Paste this with the wrestler's existing `_firepro.png` uploaded as reference:**

```text
Using the attached sprite sheet as the exact character design, proportions, face, hair, colors, and 32-bit PS1/Saturn Fire Pro Wrestling / Capcom CPS-2 arcade pixel art style reference, generate a clean 4-row by 4-column (4x4 = 16 equal cells) 2D game sprite sheet of [WRESTLER NAME & GEAR] on a flat, solid, uniform chroma-green background (#2d7a4c).

CRITICAL TECHNICAL RULES:
- STRICT 4x4 grid (4 rows, 4 columns, 16 evenly spaced full-body sprites). NO grid lines, NO borders, NO text, NO numbers, NO shadows on the ground.
- Every single sprite faces RIGHT in side/three-quarter arcade wrestling view.
- Every single sprite MUST be the EXACT SAME height and scale, with head top and boot bottoms aligned level across all 16 cells (NO vertical bouncing, NO zooming, NO cropping).
- Crisp dark 1px pixel art outlines, bold 32-bit cel-shaded muscles and attire, NO blur, NO glow, NO anti-aliased green halo.

EXACT 16-FRAME ANIMATION LAYOUT:
ROW 1 (Walk Cycle Frames 1–4 — First Step):
  Cell 1,1: Walk Contact Right — right boot stepping forward heel-down, left boot back, left arm forward, right arm back, upright wrestling combat guard.
  Cell 1,2: Walk Down/Plant — weight settling onto flat right boot, left heel lifting behind, arms mid-swing.
  Cell 1,3: Walk Passing — right leg straight directly under hips, left knee bent passing right beside right leg, arms close to torso.
  Cell 1,4: Walk Push-Off — right foot pushing back, left knee lifting forward, right arm swinging forward.

ROW 2 (Walk Cycle Frames 5–8 — Opposite Step to Complete Seamless Loop):
  Cell 2,1: Walk Contact Left — left boot stepping forward heel-down, right boot back, right arm forward, left arm back.
  Cell 2,2: Walk Down/Plant — weight settling onto flat left boot, right heel lifting behind, arms mid-swing.
  Cell 2,3: Walk Passing — left leg straight directly under hips, right knee bent passing right beside left leg, arms close to torso.
  Cell 2,4: Walk Push-Off — left foot pushing back, right knee lifting forward, left arm swinging forward (flows seamlessly back into Cell 1,1).

ROW 3 (Run Cycle Frames 1–4 — First Sprint Stride):
  Cell 3,1: Run Drive Right — athletic forward torso lean, right knee driving high forward, left leg extended pushing powerfully behind, elbows pumping.
  Cell 3,2: Run Reach Right — right shin reaching forward to strike mat, left boot kicked high behind glutes.
  Cell 3,3: Run Plant/Absorb Right — right boot planted directly under chest, left knee swinging swiftly forward under hips.
  Cell 3,4: Run Launch Right — right leg driving powerfully back, left knee exploding upward and forward.

ROW 4 (Run Cycle Frames 5–8 — Opposite Sprint Stride to Complete Seamless Loop):
  Cell 4,1: Run Drive Left — athletic forward torso lean, left knee driving high forward, right leg extended behind, opposite arms pumping.
  Cell 4,2: Run Reach Left — left shin reaching forward to strike mat, right boot kicked high behind glutes.
  Cell 4,3: Run Plant/Absorb Left — left boot planted directly under chest, right knee swinging swiftly forward under hips.
  Cell 4,4: Run Launch Left — left leg driving powerfully back, right knee exploding upward and forward (flows seamlessly back into Cell 3,1).
```

---

## Optional Master Prompt B: 4×4 16-Frame Combat Sheet (`*_combat16.png` — 6 Punch + 6 Kick + 4 Stomp!)

> **Drop as `assets/<name>_combat16.png` for true Street Fighter III crisp 6-frame strikes!**

```text
Using the attached sprite sheet as the exact character design, proportions, face, hair, colors, and 32-bit PS1/Saturn Fire Pro Wrestling / Capcom CPS-2 arcade pixel art style reference, generate a clean 4-row by 4-column (4x4 = 16 equal cells) 2D game combat sprite sheet of [WRESTLER NAME & GEAR] on a flat, solid, uniform chroma-green background (#2d7a4c).

CRITICAL TECHNICAL RULES:
- STRICT 4x4 grid (4 rows, 4 columns, 16 evenly spaced full-body sprites). NO grid lines, NO borders, NO text, NO numbers, NO ground shadows.
- Every sprite faces RIGHT, exact same scale & height, both planted boots firmly grounded on the same horizontal baseline. Crisp dark 1px outlines, zero blur.

EXACT 16-FRAME COMBAT LAYOUT:
ROW 1 (Punch Frames 1–4):
  Cell 1,1: Guard Ready — tight boxing stance, fists up.
  Cell 1,2: Deep Wind-Up — rear right shoulder coiled back, fist cocked behind hip/cheek.
  Cell 1,3: Explosive Punch Launch — torso twisting forward, right forearm driving straight ahead.
  Cell 1,4: Full Punch Peak Extension — right arm 100% locked out horizontally forward, full shoulder turn.
ROW 2 (Punch Recovery 5–6 + Kick Wind-Up 1–2):
  Cell 2,1: Punch Follow-Through — arm relaxing slightly forward, weight shifting back.
  Cell 2,2: Punch Retract — fist pulling halfway back to guard.
  Cell 2,3: Kick Shift — weight shifting cleanly onto planted rear left boot, guard tight.
  Cell 2,4: Kick Knee Chamber — front right knee snapped high to chest height, boot tucked ready to fire.
ROW 3 (Kick Strike & Recovery 3–6):
  Cell 3,1: Kick Mid-Snap — right shin whipping rapidly outward from hip.
  Cell 3,2: Full High Big Boot Peak — right leg 100% straight horizontally forward at chest/head height, torso leaning back for balance.
  Cell 3,3: Kick Recoil — leg folding halfway back toward chamber.
  Cell 3,4: Kick Re-Plant — front right boot touching down back into fighting stance.
ROW 4 (Ground Stomp Frames 1–4):
  Cell 4,1: Stomp Lift — looking down at mat, right knee lifting high with boot cocked.
  Cell 4,2: Stomp Apex — right boot held high directly over target, arms out for balance.
  Cell 4,3: Stomp Crush — right boot stomping violently straight down onto mat, torso driving down.
  Cell 4,4: Stomp Recovery — lifting back up to ready stance.
```

---

## All 24 Legends — Exact Reference Sheet, Auto-Discovered Filename & Character Plug-In

> Start with your favorite 2–4 legends (e.g., **Hulk Hogan**, **Macho Man**, **Mr. Perfect**, **Stone Cold**) to see the instant 8-frame walk + 8-frame run upgrade in-game!

| # | Legend | Upload Reference (`assets/`) | Save As (`assets/`) | `[WRESTLER NAME & GEAR]` Plug-In |
|---|---|---|---|---|
| 1 | **Hulk Hogan** | `hulk_hogan_firepro.png` | `hulk_hogan_loco16.png` | `Hulk Hogan — red bandana, blonde handlebar mustache, tanned huge physique, yellow trunks, red kneepads, yellow boots` |
| 2 | **Macho Man** | `macho_man_firepro.png` | `macho_man_loco16.png` | `Macho Man Randy Savage — purple/gold bandana, beard, sunglasses, yellow trunks with stars, purple kneepads, yellow boots` |
| 3 | **Mr. Perfect** | `mr_perfect_firepro.png` | `mr_perfect_loco16.png` | `Mr. Perfect Curt Hennig — curly blonde mullet, neon chartreuse-green and black wrestling singlet, black kneepads, black boots` |
| 4 | **Jake Roberts** | `jake_roberts_firepro.png` | `jake_roberts_loco16.png` | `Jake "The Snake" Roberts — dark mullet and mustache, dark green/black snakeskin tights, black boots` |
| 5 | **Rick Rude** | `rick_rude_firepro.png` | `rick_rude_loco16.png` | `Ravishing Rick Rude — dark wavy hair, mustache, sculpted physique, vibrant painted airbrush tights, black boots` |
| 6 | **Stone Cold** | `stone_cold_firepro.png` | `stone_cold_loco16.png` | `Stone Cold Steve Austin — bald head, goatee, black trunks, black knee braces, black boots` |
| 7 | **The Rock** | `the_rock_firepro.png` | `the_rock_loco16.png` | `The Rock — short black hair, Brahma bull tattoo, black trunks, black elbow pad, black kneepads & boots` |
| 8 | **Ultimate Warrior** | `ultimate_warrior_firepro.png` | `ultimate_warrior_loco16.png` | `Ultimate Warrior — neon orange/green face paint, wild brown hair, colorful arm tassels, bright patterned trunks & boots` |
| 9 | **Ric Flair** | `ric_flair_firepro.png` | `ric_flair_loco16.png` | `Ric Flair — bleach-blonde hair, red trunks, red kneepads, red boots with white laces` |
| 10 | **Shawn Michaels** | `shawn_michaels_firepro.png` | `shawn_michaels_loco16.png` | `Shawn Michaels — long blonde hair, red/white heart-patterned chaps-style tights, white/red boots` |
| 11 | **Sting** | `sting_firepro.png` | `sting_loco16.png` | `Crow Sting — black/white face paint, long black hair, black singlet with white scorpion emblem, black boots` |
| 12 | **Bret Hart** | `bret_hart_firepro.png` | `bret_hart_loco16.png` | `Bret "Hitman" Hart — long wet black hair, hot pink and black singlet/tights with skull emblem, black boots with pink trim` |
| 13 | **Owen Hart** | `owen_hart_firepro.png` | `owen_hart_loco16.png` | `Owen Hart — blonde hair, black and pink-accented singlet/tights, black boots` |
| 14 | **Scott Hall** | `scott_hall_firepro.png` | `scott_hall_loco16.png` | `Scott Hall (nWo) — slicked black hair with hair curl, black trunks with blood/drip motif, black elbow pad, black boots` |
| 15 | **Kevin Nash** | `kevin_nash_firepro.png` | `kevin_nash_loco16.png` | `Kevin Nash (nWo) — towering 7-foot frame, long dark hair/goatee, black/silver nWo singlet and long tights, black boots` |
| 16 | **DDP** | `ddp_firepro.png` | `ddp_loco16.png` | `Diamond Dallas Page — long dirty-blonde hair, taped ribs, dark blue jeans-style tights, black boots` |
| 17 | **Booker T** | `booker_t_firepro.png` | `booker_t_loco16.png` | `Booker T — short braids/dreads, muscular physique, black/flame-accented trunks, white elbow/wrist tape, black boots` |
| 18 | **Roddy Piper** | `roddy_piper_firepro.png` | `roddy_piper_loco16.png` | `Rowdy Roddy Piper — brown curly hair, blue trunks, white/red knee socks, black boots` |
| 19 | **Million Dollar Man** | `million_dollar_man_firepro.png` | `million_dollar_man_loco16.png` | `Ted DiBiase — brown hair and beard, black and gold dollar-sign trunks, black kneepads, gold-trimmed black boots` |
| 20 | **Earthquake** | `earthquake_firepro.png` | `earthquake_loco16.png` | `Earthquake — massive bearded superheavyweight, royal blue singlet with shark/quake emblem, black boots` |
| 21 | **Yokozuna** | `yokozuna_firepro.png` | `yokozuna_loco16.png` | `Yokozuna — massive 580-lb sumo frame, topknot hair, red mawashi belt over black tights, bare taped feet` |
| 22 | **Lex Luger** | `lex_luger_firepro.png` | `lex_luger_loco16.png` | `Lex Luger — blonde hair, chiseled bodybuilder physique, blue/red star-spangled trunks, white boots` |
| 23 | **Sycho Sid** | `sycho_sid_firepro.png` | `sycho_sid_loco16.png` | `Sycho Sid — towering curly-blonde powerhouse, black trunks, black kneepads, black boots` |
| 24 | **John Cena** | `john_cena_firepro.png` | `john_cena_loco16.png` | `John Cena — short buzz cut, lime-green wristbands and cap/accents, blue denim jorts, black sneakers` |
