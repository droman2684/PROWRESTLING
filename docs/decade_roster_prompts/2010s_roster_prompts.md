# 2010s Wrestling Stars — 32-Bit Arcade Sprite Sheet Prompts

10 iconic 2010s WWE, NJPW & Women's Revolution headliners **not currently in `src/roster.py`**.

Every prompt matches the exact **3×5 (15-pose)** layout, 32-bit CPS-2 / *Fire Pro Wrestling* pixel art aesthetic, proportions, and flat matte chroma-green (`#2d7a47`) background of `assets/*_firepro.png` so each sheet drops directly into `src/sprite_32bit.py`.

## Generation Spec
- **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
- **Background:** 100% solid flat uniform matte chroma-green `#2d7a47` (no grid lines, boxes, text, or ground shadows)
- **Optional `angles16` Follow-Up:** Attach the generated `assets/<slug>_firepro.png` with the `angles16` template at the bottom of this file to generate `assets/<slug>_angles16.png`.

---

## 1. CM Punk *(2011 Summer of Punk — Best in the World)*
- **Save as:** `assets/cm_punk_firepro.png`
- **Roster Preset:** `id: "cmpunk"`, `name: "CM PUNK"`, `nickname: "BEST IN THE WORLD"`, `height: 186`, `speed: 1.08`, `power: 1.04`, `finisher: "GO TO SLEEP"` (`impact`), `ai_style: "technical"`, `alignment: "tweener"`, `weight_class: "cruiser"`, `color: (242, 202, 48)`

```text
2011 WWE Straight Edge rebel striker (CM Punk style): lean wiry 6'2" martial-arts grappler with slicked-back medium dark hair and trimmed beard, heavily tattooed colorful sleeve arms and chest ink, heavily taped white fists and wrists marked with bold black X emblems, bright yellow and jet-black wrestling trunks with crimson star trim, black knee pads and yellow-and-black kickpads over black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 2. Daniel Bryan *(2014 WrestleMania XXX — The YES! Movement)*
- **Save as:** `assets/daniel_bryan_firepro.png`
- **Roster Preset:** `id: "bryan"`, `name: "DANIEL BRYAN"`, `nickname: "AMERICAN DRAGON"`, `height: 178`, `speed: 1.12`, `power: 1.02`, `finisher: "YES! LOCK"` (`submission`), `ai_style: "technical"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (186, 46, 62)`

```text
2014 WWE underdog technical grappler (Daniel Bryan style): compact muscular 5'10" fighter with wild shoulder-length brown hair and thick full rustic beard, fierce passionate expression, white taped wrists, deep maroon-red wrestling trunks with crisp white and black side stripes, black knee pads and maroon-and-white laced MMA kickpads over black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 3. Seth Rollins *(2015–2018 The Architect / Kingslayer)*
- **Save as:** `assets/seth_rollins_firepro.png`
- **Roster Preset:** `id: "rollins"`, `name: "SETH ROLLINS"`, `nickname: "THE ARCHITECT"`, `height: 186`, `speed: 1.13`, `power: 1.04`, `finisher: "CURB STOMP"` (`impact`), `ai_style: "highflyer"`, `alignment: "tweener"`, `weight_class: "cruiser"`, `color: (242, 198, 54)`

```text
2016 WWE agile visionary wrestler (Seth Rollins style): lean chiseled 6'1" athlete with long wet dark brown hair and neatly trimmed dark beard, intense determined expression, bare sculpted torso, black fingerless tactical gloves, sleek matte jet-black full-length wrestling pants accented with sharp metallic gold armor-seam stripes down the legs, and heavy black lace-up combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 4. Roman Reigns *(2016–2019 The Big Dog / Tribal Chief)*
- **Save as:** `assets/roman_reigns_firepro.png`
- **Roster Preset:** `id: "roman"`, `name: "ROMAN REIGNS"`, `nickname: "THE BIG DOG"`, `height: 192`, `speed: 1.04`, `power: 1.24`, `finisher: "SPEAR"` (`impact`), `ai_style: "powerhouse"`, `alignment: "tweener"`, `weight_class: "heavy"`, `color: (218, 46, 52)`

```text
2017 WWE powerhouse Samoan headliner (Roman Reigns style): towering 6'3" 265-pound broad-shouldered muscular fighter with long wet black hair and full trimmed dark beard, intricate black Samoan tribal tattoo sleeve covering right arm and shoulder, fitted jet-black tactical armor vest with crimson chest emblem, signature red-and-black armored right Superman-punch gauntlet glove, black cargo tactical trousers and heavy black combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 5. Kenny Omega *(2017–2018 NJPW — The Best Bout Machine)*
- **Save as:** `assets/kenny_omega_firepro.png`
- **Roster Preset:** `id: "omega"`, `name: "KENNY OMEGA"`, `nickname: "BEST BOUT MACHINE"`, `height: 184`, `speed: 1.15`, `power: 1.08`, `finisher: "ONE-WINGED ANGEL"` (`impact`), `ai_style: "highflyer"`, `alignment: "tweener"`, `weight_class: "heavy"`, `color: (116, 198, 248)`

```text
2018 NJPW Japanese-style elite striker-grappler (Kenny Omega style): sculpted athletic 6'0" physique with wild curly golden-blonde hair and light beard, intense anime-hero gaze, black forearm guards and white taped wrists, jet-black full-length wrestling tights decorated with gleaming metallic silver and electric-cyan angel-wing side panels, black knee pads and sleek black-and-silver laced wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 6. Kazuchika Okada *(2017 NJPW — The Rainmaker)*
- **Save as:** `assets/kazuchika_okada_firepro.png`
- **Roster Preset:** `id: "okada"`, `name: "KAZUCHIKA OKADA"`, `nickname: "THE RAINMAKER"`, `height: 192`, `speed: 1.08`, `power: 1.12`, `finisher: "RAINMAKER"` (`impact`), `ai_style: "allrounder"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (248, 206, 56)`

```text
2017 NJPW Japanese heavyweight champion (Kazuchika Okada style): tall lean regal 6'3" athletic build with stylish swept bleached-blonde hair, calm confident royal expression, white wrist tape, ornate gleaming metallic gold and jet-black wrestling trunks with crimson jewel-stripe accents, gold elbow pad on right arm, black knee pads and shimmering gold-and-black laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and shimmering cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 7. Becky Lynch *(2019 WrestleMania 35 — The Man)*
- **Save as:** `assets/becky_lynch_firepro.png`
- **Roster Preset:** `id: "becky"`, `name: "BECKY LYNCH"`, `nickname: "THE MAN"`, `height: 170`, `speed: 1.10`, `power: 1.00`, `finisher: "DIS-ARM-HER"` (`submission`), `ai_style: "brawler"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (248, 124, 42)`

```text
2019 WWE main-event women's brawler (Becky Lynch style): athletic fierce Irish fighter with vivid fiery bright-orange wavy shoulder-length hair, intense fearless scowl, sleek black leather-textured cropped wrestling top with metallic gold studs and trim, black fingerless combat gloves, matching black leather-panel wrestling pants with gold geometric straps, and tall black combat wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 8. Charlotte Flair *(2018 The Queen)*
- **Save as:** `assets/charlotte_flair_firepro.png`
- **Roster Preset:** `id: "charlotte"`, `name: "CHARLOTTE FLAIR"`, `nickname: "THE QUEEN"`, `height: 180`, `speed: 1.09`, `power: 1.08`, `finisher: "FIGURE-EIGHT"` (`submission`), `ai_style: "technical"`, `alignment: "heel"`, `weight_class: "cruiser"`, `color: (76, 148, 246)`

```text
2018 WWE regal women's powerhouse technician (Charlotte Flair style): tall athletic 5'10" muscular physique with long flowing golden-blonde hair, confident regal expression, ornate royal-blue and sparkling metallic-gold wrestling gear (fitted sleeveless athletic top and matching trunks with gold filigree trim), white wrist tape, black knee pads and gleaming royal-blue and gold tall laced wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 9. Bray Wyatt *(2015–2019 Eater of Worlds / The Fiend)*
- **Save as:** `assets/bray_wyatt_firepro.png`
- **Roster Preset:** `id: "bray"`, `name: "BRAY WYATT"`, `nickname: "EATER OF WORLDS"`, `height: 190`, `speed: 0.99`, `power: 1.20`, `finisher: "SISTER ABIGAIL"` (`impact`), `ai_style: "brawler"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (186, 62, 62)`

```text
2019 WWE eerie horror powerhouse wrestler (The Fiend / Bray Wyatt style): thick broad-shouldered 285-pound intimidating brawler wearing a sinister cracked pale-bone horror clown mask with wild dark dreadlocks flowing behind, dark sleeveless tattered black shirt showing heavily tattooed muscular arms, crimson-red and black striped leather-patched heavy wrestling trousers, red fingerless gloves and rugged black work boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and dramatic cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed horror mask for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 10. Kevin Owens *(2016 The Prizefighter)*
- **Save as:** `assets/kevin_owens_firepro.png`
- **Roster Preset:** `id: "ko"`, `name: "KEVIN OWENS"`, `nickname: "THE PRIZEFIGHTER"`, `height: 184`, `speed: 1.04`, `power: 1.16`, `finisher: "POP-UP POWERBOMB"` (`impact`), `ai_style: "brawler"`, `alignment: "tweener"`, `weight_class: "heavy"`, `color: (212, 220, 232)`

```text
2016 WWE hard-hitting prizefighter brawler (Kevin Owens style): stocky powerful 266-pound thick-chested street-fighter build with short dark hair, full thick dark beard, intense sneer, tattooed forearms, white taped wrists, sleeveless matte jet-black athletic t-shirt with bold white duct-tape-style KO graphic across chest, baggy black athletic basketball-style fight shorts, black knee pads and black-and-white wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Optional `angles16` Multi-Angle Locomotion Prompt Template
Attach the generated `assets/<slug>_firepro.png` as a reference image and save output to `assets/<slug>_angles16.png`:

```text
Using the attached sprite sheet as the exact character design, proportions, face, hair, musculature, colors, and 32-bit PS1/Saturn Fire Pro Wrestling / Capcom CPS-2 arcade pixel art style reference, generate a clean 4-row by 4-column (4x4 = 16 equal cells) 2D multi-angle wrestling locomotion sprite sheet of [WRESTLER NAME] on a flat, solid, uniform chroma-green background (#2d7a4c). STRICT 4x4 grid, NO grid lines, NO borders, NO text, NO ground shadows. Keep exact same height and boot-line alignment across all 16 cells:
ROW 1: Front-3/4 Walk Toward Camera (4-frame loop facing down-right).
ROW 2: Rear-3/4 Walk Away from Camera (4-frame loop facing up-right showing full back/hair/trunks).
ROW 3: Opponent-Facing Backpedal (4-frame loop facing RIGHT while stepping backward LEFT).
ROW 4: Cell 4,1 Front-facing 3D pivot turn A; Cell 4,2 3/4 pivot completion B; Cell 4,3 Guarded step forward; Cell 4,4 Guarded step back.
```
