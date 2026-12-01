# 2000s Wrestling Stars — 32-Bit Arcade Sprite Sheet Prompts

10 iconic 2000s WWE Ruthless Aggression & TNA Impact stars **not currently in `src/roster.py`** (curated top-10 shortlist complementing `docs/missing_2000s_stars_sprite_prompts.md`).

Every prompt matches the exact **3×5 (15-pose)** layout, 32-bit CPS-2 / *Fire Pro Wrestling* pixel art aesthetic, proportions, and flat matte chroma-green (`#2d7a47`) background of `assets/*_firepro.png` so each sheet drops directly into `src/sprite_32bit.py`.

## Generation Spec
- **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
- **Background:** 100% solid flat uniform matte chroma-green `#2d7a47` (no grid lines, boxes, text, or ground shadows)
- **Optional `angles16` Follow-Up:** Attach the generated `assets/<slug>_firepro.png` with the `angles16` template at the bottom of this file to generate `assets/<slug>_angles16.png`.

---

## 1. Brock Lesnar *(2003 The Next Big Thing)*
- **Save as:** `assets/brock_lesnar_firepro.png`
- **Roster Preset:** `id: "lesnar"`, `name: "BROCK LESNAR"`, `nickname: "THE BEAST"`, `height: 194`, `speed: 1.06`, `power: 1.30`, `finisher: "F-5"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (218, 52, 52)`

```text
2003 Ruthless Aggression beast powerhouse wrestler (Brock Lesnar style): freakishly massive broad-shouldered 6'3" 295-pound muscular titan with short spiky blonde crew-cut hair, scowling square jaw, huge dark tribal tattoo across upper back and shoulders, black MMA fingerless gloves, plain jet-black wrestling trunks with subtle silver trim, black knee pads and heavy laced black amateur wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 2. Kurt Angle *(2003 Olympic Hero / Wrestling Machine)*
- **Save as:** `assets/kurt_angle_firepro.png`
- **Roster Preset:** `id: "angle"`, `name: "KURT ANGLE"`, `nickname: "OLYMPIC HERO"`, `height: 184`, `speed: 1.09`, `power: 1.12`, `finisher: "ANGLE SLAM"` (`impact`), `ai_style: "technical"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (68, 134, 244)`

```text
2003 Ruthless Aggression Olympic champion wrestler (Kurt Angle style): compact ultra-intense sculpted muscular grappler with a clean shaved bald head, fierce determined jaw, vibrant red/white/royal-blue patriotic stars-and-stripes sleeveless amateur wrestling singlet, white wrist tape, black knee pads and crisp white-and-blue amateur wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 3. Randy Orton *(2006 The Legend Killer)*
- **Save as:** `assets/randy_orton_firepro.png`
- **Roster Preset:** `id: "orton"`, `name: "RANDY ORTON"`, `nickname: "THE VIPER"`, `height: 196`, `speed: 1.06`, `power: 1.12`, `finisher: "RKO"` (`impact`), `ai_style: "dirty_tech"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (94, 178, 242)`

```text
2006 Ruthless Aggression apex predator wrestler (Randy Orton style): tall lean sculpted 6'5" athletic build with short buzzed dark brown hair, cold intense smirk, detailed black tribal tattoos covering upper arms and forearms, white taped wrists, sleek royal-blue and jet-black wrestling trunks with silver lightning trim, black knee pads and tall laced black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 4. Batista *(2005 The Animal)*
- **Save as:** `assets/batista_firepro.png`
- **Roster Preset:** `id: "batista"`, `name: "BATISTA"`, `nickname: "THE ANIMAL"`, `height: 198`, `speed: 0.98`, `power: 1.26`, `finisher: "BATISTA BOMB"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (218, 44, 58)`

```text
2005 Ruthless Aggression powerhouse titan (Batista style): towering 6'6" 290-pound shredded bodybuilder with closely cropped dark hair and sharp goatee, iconic black tribal dragon tattoos across biceps and black sun tattoo around belly button, white taped fingers and wrists, crimson-red and black wrestling trunks with metallic silver emblem, black elbow pad, black knee pads and heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 5. Edge *(2007 The Rated-R Superstar)*
- **Save as:** `assets/edge_firepro.png`
- **Roster Preset:** `id: "edge"`, `name: "EDGE"`, `nickname: "RATED-R SUPERSTAR"`, `height: 196`, `speed: 1.07`, `power: 1.08`, `finisher: "SPEAR"` (`impact`), `ai_style: "dirty_tech"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (224, 52, 74)`

```text
2007 WWE Rated-R Superstar wrestler (Edge style): tall athletic 6'5" frame with wild long wavy dirty-blonde hair, scruffy goatee and intense scheming expression, dark bicep tattoos, white wrist tape, jet-black full-length wrestling tights emblazoned with sharp crimson-red and metallic silver star patterns down both legs, black laced boots with red trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 6. Chris Jericho *(2001–2002 Y2J Undisputed Champion)*
- **Save as:** `assets/chris_jericho_firepro.png`
- **Roster Preset:** `id: "jericho"`, `name: "CHRIS JERICHO"`, `nickname: "Y2J"`, `height: 184`, `speed: 1.08`, `power: 1.02`, `finisher: "WALLS OF JERICHO"` (`submission`), `ai_style: "technical"`, `alignment: "heel"`, `weight_class: "cruiser"`, `color: (106, 178, 248)`

```text
2002 WWE Y2J Undisputed Champion technical wrestler (Chris Jericho style): lean muscular frame with long golden-blonde rockstar hair and trimmed goatee, cocky smirk, white taped wrists, jet-black full-length wrestling tights with electric-blue and metallic silver lightning/barbed trim down both legs, black knee pads and silver-trimmed black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 7. Jeff Hardy *(2008 The Charismatic Enigma)*
- **Save as:** `assets/jeff_hardy_firepro.png`
- **Roster Preset:** `id: "jeff_hardy"`, `name: "JEFF HARDY"`, `nickname: "CHARISMATIC ENIGMA"`, `height: 186`, `speed: 1.15`, `power: 0.98`, `finisher: "SWANTON BOMB"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (154, 96, 248)`

```text
2008 WWE extreme high-flyer (Jeff Hardy style): lean athletic daredevil with wild spiky dark hair streaked with bright electric-purple and cyan highlights, goatee, tight black sleeveless mesh tank top over toned torso, layered neon-purple and cyan striped arm sleeves and fingerless gloves, baggy black cargo pants with silver chain detail and neon accents, chunky black athletic sneakers. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 8. AJ Styles *(2006 TNA X-Division — The Phenomenal One)*
- **Save as:** `assets/aj_styles_firepro.png`
- **Roster Preset:** `id: "aj_styles"`, `name: "AJ STYLES"`, `nickname: "THE PHENOMENAL ONE"`, `height: 178`, `speed: 1.15`, `power: 1.02`, `finisher: "STYLES CLASH"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (54, 142, 246)`

```text
2006 TNA X-Division phenomenal high-flyer (AJ Styles style): sculpted athletic 5'11" wrestler with short spiky brown hair and intense focus, royal-blue fingerless athletic gloves with white accent, vibrant royal-blue and crisp white wrestling trunks with bold blue/white lightning trim, white elbow pad, royal-blue and white kickpads over wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 9. Samoa Joe *(2006 TNA Undefeated — Samoan Submission Machine)*
- **Save as:** `assets/samoa_joe_firepro.png`
- **Roster Preset:** `id: "samoa_joe"`, `name: "SAMOA JOE"`, `nickname: "SUBMISSION MACHINE"`, `height: 188`, `speed: 1.05`, `power: 1.22`, `finisher: "MUSCLE BUSTER"` (`impact`), `ai_style: "brawler"`, `alignment: "tweener"`, `weight_class: "heavy"`, `color: (224, 52, 52)`

```text
2006 TNA undefeated powerhouse striker (Samoa Joe style): thick hard-hitting 285-pound athletic Samoan fighter with short spiky dark hair, intense mean scowl, white taped wrists, signature half-crimson-red and half-jet-black split MMA-style wrestling shorts with gold trim, black knee pads and crisp white athletic ankle tape over black low-cut combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 10. Big Show *(2004 World's Largest Athlete)*
- **Save as:** `assets/big_show_firepro.png`
- **Roster Preset:** `id: "big_show"`, `name: "BIG SHOW"`, `nickname: "LARGEST ATHLETE"`, `height: 212`, `speed: 0.84`, `power: 1.32`, `finisher: "CHOKESLAM"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (168, 176, 192)`

```text
2004 WWE colossal 7-foot giant (Big Show style): gargantuan 500-pound towering broad-chested super-heavyweight with shaved bald head, thick dark goatee, menacing scowl, matte jet-black one-shoulder-strap sleeveless wrestling singlet leaving one massive shoulder bare, black wrist tape, black knee pads and giant black laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich heavy cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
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
