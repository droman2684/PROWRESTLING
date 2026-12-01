# 2020s Wrestling Stars — 32-Bit Arcade Sprite Sheet Prompts

10 iconic 2020s WWE, AEW & international modern main-eventers **not currently in `src/roster.py`**.

Every prompt matches the exact **3×5 (15-pose)** layout, 32-bit CPS-2 / *Fire Pro Wrestling* pixel art aesthetic, proportions, and flat matte chroma-green (`#2d7a47`) background of `assets/*_firepro.png` so each sheet drops directly into `src/sprite_32bit.py`.

## Generation Spec
- **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
- **Background:** 100% solid flat uniform matte chroma-green `#2d7a47` (no grid lines, boxes, text, or ground shadows)
- **Optional `angles16` Follow-Up:** Attach the generated `assets/<slug>_firepro.png` with the `angles16` template at the bottom of this file to generate `assets/<slug>_angles16.png`.

---

## 1. Cody Rhodes *(2024 WrestleMania XL — The American Nightmare)*
- **Save as:** `assets/cody_rhodes_firepro.png`
- **Roster Preset:** `id: "cody"`, `name: "CODY RHODES"`, `nickname: "AMERICAN NIGHTMARE"`, `height: 188`, `speed: 1.07`, `power: 1.08`, `finisher: "CROSS RHODES"` (`impact`), `ai_style: "allrounder"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (68, 134, 244)`

```text
2024 WWE flagship babyface champion (Cody Rhodes style): athletic sculpted 6'2" wrestler with neatly styled bleached platinum-blonde hair, clean-shaven heroic jaw, small patriotic skull tattoo on right side of neck, bare muscular torso, white taped wrists, crisp royal-blue, crimson-red, and white full-length wrestling tights with bold metallic gold trim and weight-belt-inspired waistband, tall snow-white laced wrestling boots with gold trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 2. Gunther *(2024 The Ring General)*
- **Save as:** `assets/gunther_firepro.png`
- **Roster Preset:** `id: "gunther"`, `name: "GUNTHER"`, `nickname: "THE RING GENERAL"`, `height: 194`, `speed: 0.99`, `power: 1.24`, `finisher: "POWERBOMB"` (`impact`), `ai_style: "brawler"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (206, 46, 52)`

```text
2024 European old-school heavyweight powerhouse (Gunther style): towering imposing 6'4" broad-shouldered muscular Austrian striker with short slicked-back dark brown hair, stern stoic expression, bare broad chest, crisp white taped wrists, classic plain matte jet-black wrestling trunks with subtle deep-crimson piping, plain black knee pads and old-school tall laced black leather wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and crisp muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 3. Rhea Ripley *(2024 Mami / The Eradicator)*
- **Save as:** `assets/rhea_ripley_firepro.png`
- **Roster Preset:** `id: "rhea"`, `name: "RHEA RIPLEY"`, `nickname: "THE ERADICATOR"`, `height: 176`, `speed: 1.07`, `power: 1.14`, `finisher: "RIPTIDE"` (`impact`), `ai_style: "powerhouse"`, `alignment: "tweener"`, `weight_class: "cruiser"`, `color: (168, 76, 232)`

```text
2024 gothic women's powerhouse wrestler (Rhea Ripley style): muscular sculpted athletic build with jet-black wolf-cut mullet hair, dramatic dark gothic eye makeup and black lipstick, extensive black tattoos across arms and legs, edgy matte black leather harness wrestling top with metallic silver spikes and royal-purple accents, black leather-strapped wrestling shorts/leggings, studded wrist cuffs and heavy platform black lace-up combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 4. Will Ospreay *(2024 The Aerial Assassin)*
- **Save as:** `assets/will_ospreay_firepro.png`
- **Roster Preset:** `id: "ospreay"`, `name: "WILL OSPREAY"`, `nickname: "AERIAL ASSASSIN"`, `height: 186`, `speed: 1.18`, `power: 1.06`, `finisher: "HIDDEN BLADE"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (238, 188, 48)`

```text
2024 elite British high-flying striker (Will Ospreay style): lean explosive 6'1" muscular physique with short tousled sandy-brown hair and light stubble, fierce athletic focus, forearm tattoo, white taped wrists, jet-black full-length wrestling tights with ornate crimson-red and gleaming gold assassin-crest side panels, black elbow pad, and sleek gold-and-black kickpads over low boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 5. MJF *(2023–2024 The Salt of the Earth)*
- **Save as:** `assets/mjf_firepro.png`
- **Roster Preset:** `id: "mjf"`, `name: "MJF"`, `nickname: "SALT OF THE EARTH"`, `height: 180`, `speed: 1.07`, `power: 1.04`, `finisher: "HEAT SEEKER"` (`impact`), `ai_style: "dirty_tech"`, `alignment: "heel"`, `weight_class: "cruiser"`, `color: (218, 178, 114)`

```text
2024 brash old-school heel wrestler (MJF style): compact sculpted muscular 5'11" build with neatly slicked-back dark brown hair, cocky smug smirk, tanned muscular torso, crisp white wrist tape, signature warm-tan, black, white, and crimson luxury-plaid patterned wrestling trunks, black knee pads and classic laced black boots with matching tan-plaid cuffs. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and sharp cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 6. Drew McIntyre *(2024 The Scottish Warrior)*
- **Save as:** `assets/drew_mcintyre_firepro.png`
- **Roster Preset:** `id: "drew"`, `name: "DREW MCINTYRE"`, `nickname: "SCOTTISH WARRIOR"`, `height: 198`, `speed: 1.03`, `power: 1.24`, `finisher: "CLAYMORE KICK"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (76, 134, 212)`

```text
2024 towering Scottish powerhouse wrestler (Drew McIntyre style): massive 6'5" 275-pound chiseled warrior with long wet dark brown hair, full rugged beard, fierce battle-ready glare, broad muscular chest, black wrist tape, matte jet-black wrestling trunks accented with bold royal-blue and crimson Scottish tartan trim, black knee pads and heavy black laced wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 7. Swerve Strickland *(2024 Whose House?)*
- **Save as:** `assets/swerve_strickland_firepro.png`
- **Roster Preset:** `id: "swerve"`, `name: "SWERVE STRICKLAND"`, `nickname: "WHOSE HOUSE?!"`, `height: 186`, `speed: 1.13`, `power: 1.06`, `finisher: "SWERVE STOMP"` (`impact`), `ai_style: "striker"`, `alignment: "tweener"`, `weight_class: "cruiser"`, `color: (232, 62, 152)`

```text
2024 charismatic modern athletic striker (Swerve Strickland style): lean sculpted 6'1" Black wrestler with stylish dark braided locs and neatly trimmed goatee, cool ruthless expression, bare toned chest with subtle tattoos, black fingerless gloves, sleek jet-black full-length street-style wrestling tights with vivid hot-magenta and metallic gold graphic stripes down the legs, and bold black-and-gold athletic high-top sneakers. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 8. Bianca Belair *(2024 The EST of WWE)*
- **Save as:** `assets/bianca_belair_firepro.png`
- **Roster Preset:** `id: "bianca"`, `name: "BIANCA BELAIR"`, `nickname: "THE EST"`, `height: 174`, `speed: 1.13`, `power: 1.14`, `finisher: "KOD"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (242, 74, 168)`

```text
2024 elite athletic women's powerhouse (Bianca Belair style): ultra-toned muscular Black woman athlete with her signature ultra-long thick black braided ponytail flowing down her back, confident radiant smile, vibrant hot-pink, jet-black, and sparkling gold high-energy two-piece athletic wrestling gear (fitted cropped top and matching full-length flared/sleek tights with gold lips/lightning accents), gold wrist cuffs and bright white athletic wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 9. LA Knight *(2024 The Megastar — YEAH!)*
- **Save as:** `assets/la_knight_firepro.png`
- **Roster Preset:** `id: "laknight"`, `name: "LA KNIGHT"`, `nickname: "THE MEGASTAR"`, `height: 186`, `speed: 1.07`, `power: 1.12`, `finisher: "BFT"` (`impact`), `ai_style: "brawler"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (248, 212, 44)`

```text
2024 throwback charismatic Attitude-style brawler (LA Knight style): shredded muscular 6'1" physique with short neat dark brown hair and light stubble, cocky intense grin, bare tanned chest, bright canary-yellow and black elbow pad and wrist tape, jet-black wrestling trunks with bold bright-yellow LA lightning trim, black knee pads and yellow-and-black laced wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and crisp muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 10. Bron Breakker *(2024 The Unpredictable Badass)*
- **Save as:** `assets/bron_breakker_firepro.png`
- **Roster Preset:** `id: "bron"`, `name: "BRON BREAKKER"`, `nickname: "BIG BAD BOOTY NEPHEW"`, `height: 184`, `speed: 1.14`, `power: 1.24`, `finisher: "SPEAR"` (`impact`), `ai_style: "powerhouse"`, `alignment: "tweener"`, `weight_class: "heavy"`, `color: (56, 206, 242)`

```text
2024 explosive next-gen powerhouse wrestler (Bron Breakker style): thick-necked ultra-muscular 6'0" 250-pound powerhouse sprinter with short cropped dark hair, intense snarling jaw, tanned sculpted arms, bold sleeveless matte black wrestling singlet splashed with vibrant electric-cyan and blaze-orange geometric tiger-stripe panels, black wrist tape, black knee pads and heavy black wrestling boots with cyan laces. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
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
