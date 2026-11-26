# Missing 1990s Wrestling Stars — 32-Bit Arcade Sprite Sheet Prompts

Ready-to-paste image generation prompts for **18 iconic 1990s WWF, WCW, and ECW legends** not yet in the 24-wrestler `ROSTER` (`src/roster.py`).

Every prompt is calibrated to match the exact **3×5 (15-pose)** layout, lighting, outline thickness, proportions, and flat matte chroma-green (`#2d7a47`) background of our existing `assets/*_firepro.png` sheets (like `shawn_michaels_firepro.png` and `scott_hall_firepro.png`) so each generated PNG drops straight into the engine and automatically compiles into all **7 dedicated 16-frame animation packs** (`grapple16`, `aerial_ground16`, `combat16`, `loco16`, `throws16`, `sell_taunt16`, and `finisher16`).

---

## Exact 3×5 Grid Spec (Matches `src/sprite_32bit.py` 1:1)

* **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
* **Background:** 100% solid flat uniform matte chroma-green **`#2d7a47`** — **NO** grid lines, **NO** borders, **NO** text/numbers, **NO** floor shadows, **NO** gradients
* **Art Style:** Crisp 32-bit arcade / CPS-2 / *Fire Pro Wrestling* hand-shaded pixel art, bold 1–2px dark ink outlines, heroic muscular proportions, consistent character scale across all 15 cells, facing **RIGHT**
* **Exact 15-Cell Pose Map:**
  * **Row 1 (Cols 1–5):** (1) Fighting Idle Guard, (2) Walk Stride A, (3) Walk Stride B, (4) Walk Stride C, (5) Run Stride A
  * **Row 2 (Cols 1–5):** (1) Run Stride B, (2) Punch Windup (fist cocked back), (3) Full Extended Punch, (4) High Standing Big-Boot Kick (right leg extended straight forward), (5) Collar-and-Elbow Grapple Reach (both hands reaching forward, SINGLE wrestler only)
  * **Row 3 (Cols 1–5):** (1) Front-Facing Victory / Overhead Lift (both arms raised high — also used for HUD portrait auto-crop!), (2) Hit Stagger (leaning back recoiling from strike), (3) Airborne Fall (mid-air horizontal tumble), (4) Flat Down on Mat (lying face-up horizontally), (5) Low Kneeling / Push-Up Get-Up Crouch

> **Important Tip for Image Generators:** Always keep **Row 2, Col 5** as a **SINGLE wrestler** reaching forward to grapple (never two wrestlers locked up), and avoid dark green outfits on `#2d7a47` — if a star wears neon/bright green accents (Triple H DX, Doink's hair), set `"preserve_bright_green": True` in `src/roster.py`.

---

## Reusable Style Suffix (Already Baked Into Every Prompt Below)

If you want to customize any wrestler's attire, keep this exact layout/style block at the end:

```text
32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Tier 1 — Essential 1990s WWF Headliners

### 1. The Undertaker *(1994–1996 Classic Deadman)*
* **Save as:** `assets/undertaker_firepro.png`
* **Roster Preset:** `id: "undertaker"`, `height: 206`, `speed: 0.94`, `power: 1.24`, `finisher: "TOMBSTONE PILEDRIVER"` (`impact`), `ai_style: "powerhouse"`, `color: (154, 86, 232)`

```text
1995 WWF Deadman pro wrestler (The Undertaker style): towering 6'10" muscular gothic heavyweight with pale complexion, long wet dark brown hair falling past shoulders, intense grim expression, sleeveless matte black singlet over dark charcoal tights, signature purple leather gloves and purple boot spats over tall black boots, tattooed forearms. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 2. Kane *(1997–1998 Debut Big Red Machine)*
* **Save as:** `assets/kane_firepro.png`
* **Roster Preset:** `id: "kane"`, `height: 208`, `speed: 0.92`, `power: 1.28`, `finisher: "CHOKESLAM"` (`impact`), `ai_style: "powerhouse"`, `color: (226, 36, 36)`

```text
1998 WWF Big Red Machine masked monster wrestler (debut Kane style): towering 7-foot broad-shouldered powerhouse wearing an iconic red and black full leather wrestling mask with long dark brown hair flowing out the back, asymmetric crimson-red and jet-black full bodysuit with one bare muscular arm and one long black sleeve, black leather glove on one hand, black knee pads and heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 3. Triple H *(1998–1999 Attitude Era / DX)*
* **Save as:** `assets/triple_h_firepro.png`
* **Roster Preset:** `id: "triple_h"`, `height: 194`, `speed: 1.02`, `power: 1.16`, `finisher: "PEDIGREE"` (`impact`), `ai_style: "brawler"`, `color: (94, 224, 72)`, `preserve_bright_green: True`

```text
1998 Attitude Era pro wrestler (Triple H style): heavily muscled 6'4" brawler with long straight golden-blonde hair, scowling intense face, black elbow pads, white taped wrists, jet-black wrestling tights with metallic silver and bright neon-lime side stripe accents, black knee pads and tall laced black wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 4. Mankind *(1997–1998 Hardcore Icon)*
* **Save as:** `assets/mankind_firepro.png`
* **Roster Preset:** `id: "mankind"`, `height: 188`, `speed: 0.96`, `power: 1.12`, `finisher: "MANDIBLE CLAW"` (`submission`), `ai_style: "brawler"`, `color: (186, 134, 82)`

```text
1998 Attitude Era hardcore brawler (Mankind style): stocky rugged heavyweight wearing a stitched dark brown leather face mask with wild shoulder-length dark brown hair and beard peeking beneath, wrinkled off-white button-up dress shirt with rolled-up sleeves and a crooked red-and-black necktie, baggy black sweatpants, white taped fingers on right hand, scuffed black leather combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 5. British Bulldog *(1992 SummerSlam Wembley Era)*
* **Save as:** `assets/british_bulldog_firepro.png`
* **Roster Preset:** `id: "bulldog"`, `height: 186`, `speed: 1.00`, `power: 1.20`, `finisher: "RUNNING POWERSLAM"` (`impact`), `ai_style: "powerhouse"`, `color: (224, 52, 68)`

```text
1992 WWF British Bulldog powerhouse wrestler (Davey Boy Smith style): ultra-muscular thick-chested powerhouse with long braided light-brown hair adorned with tiny red, white, and blue beads, clean-shaven heroic jaw, bright red/white/blue Union Jack flag long wrestling tights, white wrist tape, white knee pads and white laced boots with red trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 6. Bam Bam Bigelow *(1993–1995 Beast from the East)*
* **Save as:** `assets/bam_bam_firepro.png`
* **Roster Preset:** `id: "bambam"`, `height: 196`, `speed: 0.96`, `power: 1.24`, `finisher: "DIVING HEADBUTT"` (`impact`), `ai_style: "powerhouse"`, `color: (248, 124, 34)`

```text
1994 WWF super-heavyweight agile monster (Bam Bam Bigelow style): massive 390-pound broad barrel-chested wrestler with a bald head covered in iconic black flame tattoos, dark goatee, sleeveless black singlet emblazoned with bright blazing orange and yellow fire flames across the torso and legs, black wrist tape, black knee pads and heavy black boots with orange flame accents. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed tattooed head for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Tier 2 — Iconic 1990s WWF Tag, Monster & Character Stars

### 7. Road Warrior Animal *(Legion of Doom)*
* **Save as:** `assets/animal_firepro.png`
* **Roster Preset:** `id: "animal"`, `height: 192`, `speed: 0.98`, `power: 1.24`, `finisher: "RUNNING POWERSLAM"` (`impact`), `ai_style: "powerhouse"`, `color: (224, 42, 42)`

```text
1991 WWF Legion of Doom powerhouse wrestler (Road Warrior Animal style): massive bodybuilder build with a shaved head and thick dark mohawk, fierce red and black spider-web spiked face paint around eyes and cheeks, bare muscular torso, black leather wrist gauntlets, red and black geometric-striped wrestling trunks, red knee pads and heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face paint for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 8. Road Warrior Hawk *(Legion of Doom)*
* **Save as:** `assets/hawk_firepro.png`
* **Roster Preset:** `id: "hawk"`, `height: 192`, `speed: 1.02`, `power: 1.20`, `finisher: "FLYING CLOTHESLINE"` (`impact`), `ai_style: "brawler"`, `color: (238, 62, 52)`

```text
1991 WWF Legion of Doom powerhouse wrestler (Road Warrior Hawk style): heavily muscled brawler with an iconic reverse-mohawk (shaved center strip with dark hair on the sides), dramatic winged crimson-red and black face paint across eyes and nose, bare muscular chest, black studded wrist bands, red wrestling trunks with black lightning stripes, black knee pads and red-trimmed black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face paint for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 9. Vader *(1993–1996 WCW / WWF Mastodon)*
* **Save as:** `assets/vader_firepro.png`
* **Roster Preset:** `id: "vader"`, `height: 198`, `speed: 0.90`, `power: 1.30`, `finisher: "VADER BOMB"` (`impact`), `ai_style: "powerhouse"`, `color: (220, 32, 42)`

```text
1994 WCW/WWF monster super-heavyweight (Big Van Vader style): colossal 440-pound barrel-chested juggernaut wearing an iconic black and crimson leather wrestling mask with strapped snout over his face, sleeveless black and bright red criss-cross strap singlet with large red V emblem on chest, red elbow pads, black fingerless leather gloves, black knee pads and tall black boots with red laces. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 10. Goldust *(1996 Bizarre One)*
* **Save as:** `assets/goldust_firepro.png`
* **Roster Preset:** `id: "goldust"`, `height: 198`, `speed: 1.00`, `power: 1.08`, `finisher: "CURTAIN CALL"` (`impact`), `ai_style: "dirty_tech"`, `color: (242, 198, 42)`

```text
1996 WWF theatrical wrestler (Goldust style): tall 6'6" athletic build wearing a gleaming metallic gold and jet-black full-body zip jumpsuit with bold black angled stripes, matching gold and black geometric face paint with slicked blonde hair, black fingerless gloves and glossy metallic gold boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and shimmering gold cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed gold-and-black painted face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 11. Big Boss Man *(1991–1993 Classic Blue Guard)*
* **Save as:** `assets/big_boss_man_firepro.png`
* **Roster Preset:** `id: "bossman"`, `height: 198`, `speed: 0.99`, `power: 1.18`, `finisher: "BOSS MAN SLAM"` (`impact`), `ai_style: "brawler"`, `color: (68, 146, 238)`

```text
1992 WWF heavy brawler (Big Boss Man style): tall burly 6'6" 320-pound wrestler with short brown hair, rugged goatee, wearing a powder-blue short-sleeve corrections officer uniform shirt with gold chest badge and black clip-on tie, black leather utility belt, dark navy uniform trousers with light-blue side stripe, black fingerless gloves and shiny black police combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 12. Doink the Clown *(1993 Evil Heel Clown)*
* **Save as:** `assets/doink_firepro.png`
* **Roster Preset:** `id: "doink"`, `height: 184`, `speed: 1.05`, `power: 1.00`, `finisher: "WHOOPIE CUSHION"` (`impact`), `ai_style: "dirty_tech"`, `color: (94, 224, 96)`, `preserve_bright_green: True`

```text
1993 WWF sinister heel clown wrestler (classic Doink the Clown style): muscular athletic build with wild neon-lime frizzy clown hair flanking a white-painted face with mischievous red smile and blue eye markings, bright yellow/magenta/blue patchwork striped long-sleeve wrestling bodysuit with colorful polka-dot cuffs and ruffled collar, mismatched bright red and royal-blue wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vivid cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed clown face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Tier 3 — Iconic 1990s WCW Monday Nitro & ECW Legends

### 13. Goldberg *(1998 WCW Undefeated Streak)*
* **Save as:** `assets/goldberg_firepro.png`
* **Roster Preset:** `id: "goldberg"`, `height: 194`, `speed: 1.04`, `power: 1.28`, `finisher: "JACKHAMMER"` (`impact`), `ai_style: "powerhouse"`, `color: (216, 224, 236)`

```text
1998 WCW undefeated powerhouse wrestler (Bill Goldberg style): massively thick-necked muscular 6'4" juggernaut with shaved bald head, trimmed dark goatee, fierce snarling brow, large black tribal bicep tattoo on left shoulder, bare tanned torso, black MMA-style fingerless gloves, plain jet-black wrestling trunks, black knee pads and heavy laced black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 14. Rey Mysterio Jr. *(1997 WCW Halloween Havoc Cruiserweight)*
* **Save as:** `assets/rey_mysterio_firepro.png`
* **Roster Preset:** `id: "rey"`, `height: 168`, `speed: 1.18`, `power: 0.90`, `finisher: "HURRICANRANA"` (`impact`), `ai_style: "highflyer"`, `color: (176, 86, 244)`

```text
1997 WCW high-flying luchador wrestler (Rey Mysterio Jr. style): compact agile cruiserweight wearing an ornate vibrant purple and metallic gold traditional Mexican lucha libre mask with bold winged eye cutouts, matching sleek purple and gold long-sleeve phantom-style bodysuit with gold question-mark / cross accents, white wrist tape and shiny gold wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vivid cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed luchador mask for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 15. Chris Jericho *(1998 WCW Lionheart)*
* **Save as:** `assets/chris_jericho_firepro.png`
* **Roster Preset:** `id: "jericho"`, `height: 184`, `speed: 1.08`, `power: 1.02`, `finisher: "LIONTAMER"` (`submission`), `ai_style: "technical"`, `color: (106, 178, 248)`

```text
1998 WCW Lionheart technical wrestler (Chris Jericho style): lean muscular cruiserweight-heavyweight with long golden-blonde hair tied in a high topknot ponytail, cocky smirk and light stubble, white taped wrists, jet-black full-length wrestling tights with electric-blue and metallic silver flame/scroll trim down the legs, black knee pads and silver-trimmed black wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 16. Eddie Guerrero *(1997 WCW Latino Heat)*
* **Save as:** `assets/eddie_guerrero_firepro.png`
* **Roster Preset:** `id: "eddie"`, `height: 176`, `speed: 1.12`, `power: 1.02`, `finisher: "FROG SPLASH"` (`impact`), `ai_style: "highflyer"`, `color: (242, 74, 52)`

```text
1997 WCW charismatic technical high-flyer (Eddie Guerrero style): compact sculpted muscular build with dark wavy 90s mullet hair and intense expressive face, bare tanned chest, white wrist tape, black wrestling tights decorated with bright crimson-red and gold flame stripes down the sides, black knee pads and gleaming black-and-gold laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 17. Sabu *(1996 ECW Extreme Legend)*
* **Save as:** `assets/sabu_firepro.png`
* **Roster Preset:** `id: "sabu"`, `height: 184`, `speed: 1.10`, `power: 1.04`, `finisher: "ARABIAN FACEBUSTER"` (`impact`), `ai_style: "highflyer"`, `color: (162, 68, 224)`

```text
1996 ECW extreme hardcore high-flyer (Sabu style): sinewy scarred muscular wrestler with wild black shoulder-length hair, goatee, white athletic tape wrapped heavily around both forearms/wrists and bicep, baggy royal-purple satin harem-style wrestling pants with bright gold sash waistbelt and ankle cuffs, black curled-toe wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 18. Rob Van Dam — RVD *(1998 ECW Mr. Monday Night)*
* **Save as:** `assets/rvd_firepro.png`
* **Roster Preset:** `id: "rvd"`, `height: 184`, `speed: 1.14`, `power: 1.06`, `finisher: "FIVE-STAR FROG SPLASH"` (`impact`), `ai_style: "highflyer"`, `color: (238, 178, 42)`

```text
1998 ECW martial-arts high-flyer (Rob Van Dam style): athletic chiseled build with slicked-back brown hair in a ponytail, confident grin, white taped wrists, sleeveless jet-black wrestling singlet airbrushed with bright fiery orange, yellow, and silver yin-yang and tiger-stripe artwork across the chest, black knee pads and black laced martial-arts wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## How to Drop Any New Legend Into the Game (Instant 7×16-Frame Upgrade!)

Once you save a newly generated PNG to `assets/<name>_firepro.png` and add its entry to `src/roster.py`:

```powershell
# Automatically synthesize all 7 dedicated 16-frame packs (112 crisp frames!) for your new legend:
.venv\Scripts\python.exe src\grapple16_synth.py --ids undertaker
.venv\Scripts\python.exe src\aerial_ground16_synth.py --ids undertaker
.venv\Scripts\python.exe src\generate_all_16frame_packs.py --ids undertaker
```

The engine (`src/sprite_32bit.py`) will automatically discover all 7 sheets, build the 32-bit portrait headshot, and compile the wrestler's cached 32-bit atlas on next launch!
