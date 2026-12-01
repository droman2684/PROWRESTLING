# 16-Frame Multi-Angle 3D Locomotion Sheet Prompts (`*_angles16.png`)

The game engine ([src/sprite_32bit.py](file:///D:/FrontPageSportsProWrestling/src/sprite_32bit.py)) **automatically discovers** any `4×4` (16-frame) Multi-Angle sheet you drop into `D:\FrontPageSportsProWrestling\assets\` — **zero code changes required!**

The moment you save a `<name>_angles16.png` file into `assets/` and launch the game, that legend's disk atlas automatically rebuilds with:
- **4 true Front-3/4 Walk frames** (chest & face angled toward camera when moving down toward the front ropes)
- **4 true Rear-3/4 Walk frames** (broad back, hair & rear trunks angled away when moving up toward the back ropes)
- **4 dedicated Opponent-Facing Backpedal frames** (defensive backward footwork while staying locked facing the opponent!)
- **2 true Front-Facing 3D Pivot Turn frames** (eliminates flat mirror-flips when circling past an opponent or starting a rope run!)
- **2 Guarded Step frames** (advancing & retreating under a tight high guard!)

Combined with Phase 3.1's live **cylindrical 2.5D normal-map shading**, pose silhouette shadows, and multi-plane parallax, legends with an `_angles16.png` sheet look and move like true volumetric 3D fighters while preserving the crisp 32-bit PS1/Saturn/CPS-2 pixel art aesthetic.

---

## How to Generate a Sheet (30 Seconds per Wrestler)

1. Open **Gemini** or **Google AI Studio** (Imagen / Gemini image generation).
2. **Attach/upload** that wrestler's existing base sheet from `D:\FrontPageSportsProWrestling\assets\` (e.g., `hulk_hogan_firepro.png`) as the **visual character reference**.
3. Copy-paste the **Master Multi-Angle Prompt** below, replacing `[WRESTLER NAME & GEAR]` from the table (note the **back-of-attire details** so Row 2 Rear-3/4 looks authentic!).
4. Save the generated PNG straight into `D:\FrontPageSportsProWrestling\assets\` using the exact filename in the table (e.g., `hulk_hogan_angles16.png` or `hogan_angles16.png` — both auto-discover!).

> **Recommended Pilot Batch (Start with 4 Legends to test the dramatic 3D upgrade immediately):**
> 1. **Hulk Hogan** (`hulk_hogan_angles16.png`)
> 2. **Bret Hart** (`bret_hart_angles16.png`)
> 3. **Stone Cold** (`stone_cold_angles16.png`)
> 4. **The Rock** (`the_rock_angles16.png`)

---

## Master Prompt: 4×4 16-Frame Multi-Angle 3D Locomotion Sheet (`*_angles16.png`)

> **Paste this with the wrestler's existing `_firepro.png` uploaded as reference:**

```text
Using the attached sprite sheet as the exact character design, proportions, face, hair, musculature, colors, and 32-bit PS1/Saturn Fire Pro Wrestling / Capcom CPS-2 arcade pixel art style reference, generate a clean 4-row by 4-column (4x4 = 16 equal cells) 2D multi-angle wrestling locomotion sprite sheet of [WRESTLER NAME & GEAR] on a flat, solid, uniform chroma-green background (#2d7a4c).

CRITICAL TECHNICAL RULES:
- STRICT 4x4 grid (4 rows, 4 columns, 16 evenly spaced full-body sprites). NO grid lines, NO borders, NO text, NO numbers, NO ground shadows.
- Every single sprite MUST be the EXACT SAME height and scale, with head top and boot bottoms aligned level across all 16 cells (NO vertical bouncing, NO zooming, NO cropping).
- Crisp dark 1px pixel art outlines, bold 32-bit cel-shaded muscles and attire with strong 3D form, NO blur, NO glow, NO anti-aliased green halo.
- Keep lighting consistent from overhead-front arena spotlights across all angles.

EXACT 16-FRAME MULTI-ANGLE LAYOUT:

ROW 1 (Front-3/4 Walk Toward Camera — 4-Frame Loop, angled 45 degrees toward viewer-right):
  Cell 1,1: Front-3/4 Contact Right — full chest, face, and front attire clearly visible facing down-right toward camera; right boot stepping forward toward camera, left boot back, compact fighting guard.
  Cell 1,2: Front-3/4 Passing Right — weight planted on right boot, left knee passing forward beside right leg, torso square 3/4 toward viewer.
  Cell 1,3: Front-3/4 Contact Left — left boot stepping forward toward camera, right boot behind, opposite arm forward, full chest & face visible.
  Cell 1,4: Front-3/4 Passing Left — weight planted on left boot, right knee passing forward toward camera (loops seamlessly back to Cell 1,1).

ROW 2 (Rear-3/4 Walk Away from Camera — 4-Frame Loop, angled 45 degrees away toward back-right):
  Cell 2,1: Rear-3/4 Contact Right — broad back, traps, shoulder blades, back of head/hair, and rear attire clearly visible facing up-right away from camera; right boot stepping away, head turned slightly in profile looking right.
  Cell 2,2: Rear-3/4 Passing Right — weight planted on right boot, left heel lifting behind, full sculpted back and glutes/trunks visible.
  Cell 2,3: Rear-3/4 Contact Left — left boot stepping away toward back-right ropes, right boot trailing, broad shoulders angled away.
  Cell 2,4: Rear-3/4 Passing Left — weight planted on left boot, right knee passing away toward back ropes (loops seamlessly back to Cell 2,1).

ROW 3 (Opponent-Facing Backpedal — 4-Frame Loop, facing RIGHT while stepping BACKWARD to the LEFT):
  Cell 3,1: Backpedal Reach Back — wrestler faces RIGHT in a coiled athletic boxing/wrestling guard with eyes locked right, reaching rear left boot backward to the left, front right knee bent.
  Cell 3,2: Backpedal Weight Transfer — weight shifting onto rear left boot, front right heel dragging smoothly back to the left, fists held protectively high facing right.
  Cell 3,3: Backpedal Plant & Reset — front right boot stepping back underneath hips, rear left knee cocking to step back again, torso upright and balanced facing right.
  Cell 3,4: Backpedal Push-Off — front right boot pushing off the canvas to glide left while rear left boot extends backward again, guard tight facing right (loops seamlessly back to Cell 3,1).

ROW 4 (3D Turn-Around Pivots & Defensive Guard Steps):
  Cell 4,1: Front-Facing 3D Pivot Turn A — torso, chest, shoulders, and hips rotated squarely FRONT-FACING toward the camera mid-pivot, boots twisting on balls of feet, elbows tucked tight.
  Cell 4,2: 3/4 Pivot Completion B — shoulders and hips rotating through 3/4 front-right angle completing a smooth 180-degree turnaround into fighting stance, grounded boots.
  Cell 4,3: Guarded Step Forward — high tight forearms-up protective guard facing right while taking a compact, heavy-footed step forward to the right.
  Cell 4,4: Guarded Step Back — high tight forearms-up protective guard facing right while sliding rear foot cautiously backward to the left.
```

> **Note for Green-Gear Legends (Mr. Perfect & John Cena):** Because their gear uses bright neon/lime green, keep the chroma background strictly dark flat `#2d7a4c` (the engine's `preserve_bright_green=True` flag automatically protects their neon/lime attire!).

---

## All 25 Legends — Reference Sheet, Auto-Discovered Filename & Multi-Angle Gear Plug-In

| # | Legend | Upload Reference (`assets/`) | Save As (`assets/`) | `[WRESTLER NAME & GEAR]` Plug-In (Front & Back Details) |
|---|---|---|---|---|
| 1 | **Hulk Hogan** | `hulk_hogan_firepro.png` | `hulk_hogan_angles16.png` | `Hulk Hogan — red bandana tied at back, blonde handlebar mustache & skullet hair at back, huge tanned traps/lats, yellow trunks, red kneepads, yellow boots` |
| 2 | **Bret Hart** | `bret_hart_firepro.png` | `bret_hart_angles16.png` | `Bret "Hitman" Hart — long wet black hair down back, hot pink and black singlet with skull front emblem & black/pink back straps, pink-trimmed black boots` |
| 3 | **Stone Cold** | `stone_cold_firepro.png` | `stone_cold_angles16.png` | `Stone Cold Steve Austin — bald head, goatee, broad muscular back, solid black trunks, twin black knee braces, black lace-up boots` |
| 4 | **The Rock** | `the_rock_firepro.png` | `the_rock_angles16.png` | `The Rock — short black hair, Brahma bull tattoo on right bicep, sculpted broad back, black trunks with gold/white bull emblem on back, black elbow pad, black kneepads & boots` |
| 5 | **Macho Man** | `macho_man_firepro.png` | `macho_man_angles16.png` | `Macho Man Randy Savage — purple/gold bandana tied at back, beard, sunglasses, long dark hair, yellow trunks with stars front & back, purple kneepads, yellow boots` |
| 6 | **Ultimate Warrior** | `ultimate_warrior_firepro.png` | `ultimate_warrior_angles16.png` | `Ultimate Warrior — neon orange/green face paint, wild brown hair down upper back, colorful arm/bicep tassels, bright geometric trunks, neon kneepads & boots` |
| 7 | **Shawn Michaels** | `shawn_michaels_firepro.png` | `shawn_michaels_angles16.png` | `Shawn Michaels — long blonde hair cascading down back, red/white heart-patterned tights front & back, white/red cowboy-style boots` |
| 8 | **Ric Flair** | `ric_flair_firepro.png` | `ric_flair_angles16.png` | `Ric Flair — bleach-blonde feathered hair, broad back, crimson-red trunks, red kneepads, red boots with white laces` |
| 9 | **Sting** | `sting_firepro.png` | `sting_angles16.png` | `Crow Sting — black/white face paint, long dark hair down back, black singlet with white scorpion emblem on front and black racerback, black boots` |
| 10 | **Owen Hart** | `owen_hart_firepro.png` | `owen_hart_angles16.png` | `Owen Hart — blonde feathered hair, black and pink-accented wrestling singlet front & back, black kneepads, black boots` |
| 11 | **Mr. Perfect** | `mr_perfect_firepro.png` | `mr_perfect_angles16.png` | `Mr. Perfect Curt Hennig — curly blonde mullet down back, neon chartreuse-green and black wrestling singlet front & back, black kneepads, black boots` |
| 12 | **Jake Roberts** | `jake_roberts_firepro.png` | `jake_roberts_angles16.png` | `Jake "The Snake" Roberts — dark mullet and mustache, tall lean back, dark green/black snakeskin long tights front & back, black boots` |
| 13 | **Rick Rude** | `rick_rude_firepro.png` | `rick_rude_angles16.png` | `Ravishing Rick Rude — dark wavy hair, mustache, sculpted bodybuilder V-taper back, vibrant purple/magenta painted tights front & back, black boots` |
| 14 | **Scott Hall** | `scott_hall_firepro.png` | `scott_hall_angles16.png` | `Scott Hall (nWo) — slicked black hair with front curl, tall muscular back, black trunks with white/red drip motif front & back, black elbow pad, black boots` |
| 15 | **Kevin Nash** | `kevin_nash_firepro.png` | `kevin_nash_angles16.png` | `Kevin Nash (nWo) — towering 7-foot frame, long dark hair down back, goatee, black/silver nWo singlet and long tights front & back, black boots` |
| 16 | **DDP** | `ddp_firepro.png` | `ddp_angles16.png` | `Diamond Dallas Page — long dirty-blonde hair down back, white taped ribs wrapping torso front & back, dark blue jeans-style tights, black boots` |
| 17 | **Booker T** | `booker_t_firepro.png` | `booker_t_angles16.png` | `Booker T — short braids/dreads, chiseled athletic back, black/flame-accented trunks front & back, white elbow/wrist tape, black boots` |
| 18 | **Roddy Piper** | `roddy_piper_firepro.png` | `roddy_piper_angles16.png` | `Rowdy Roddy Piper — brown curly hair, rugged brawler back, royal-blue trunks, white/red knee socks, black lace-up boots` |
| 19 | **Million Dollar Man** | `million_dollar_man_firepro.png` | `million_dollar_man_angles16.png` | `Ted DiBiase — brown hair and beard, muscular back, black and gold dollar-sign trunks front & back, black kneepads, gold-trimmed black boots` |
| 20 | **Earthquake** | `earthquake_firepro.png` | `earthquake_angles16.png` | `Earthquake — massive bearded 460-lb superheavyweight frame, royal blue singlet with quake emblem on front & solid blue back, black boots` |
| 21 | **Yokozuna** | `yokozuna_firepro.png` | `yokozuna_angles16.png` | `Yokozuna — massive 580-lb sumo frame, topknot hair at back of head, crimson-red mawashi belt knotted at back over black tights, bare taped feet` |
| 22 | **Lex Luger** | `lex_luger_firepro.png` | `lex_luger_angles16.png` | `Lex Luger — blonde feathered hair, chiseled bodybuilder back & shoulders, blue/red star-spangled trunks front & back, white boots` |
| 23 | **Sycho Sid** | `sycho_sid_firepro.png` | `sycho_sid_angles16.png` | `Sycho Sid — towering curly-blonde powerhouse, huge wide back/traps, black trunks, black kneepads, black boots` |
| 24 | **John Cena** | `john_cena_firepro.png` | `john_cena_angles16.png` | `John Cena — short buzz cut, lime-green wristbands and cap/accents, thick muscular back, blue denim jorts with back pockets, black sneakers` |
| 25 | **Isabel Roman** | `isabel_roman_firepro.png` | `isabel_roman_angles16.png` | `Isabel Roman — athletic striker frame, long dark ponytail down back, orange-and-black combat wrestling top & shorts/tights, taped wrists, dark striker boots` |
