# Missing 2000s Wrestling Stars — 32-Bit Arcade Sprite Sheet Prompts

Ready-to-paste image generation prompts for **18 iconic 2000s WWE Ruthless Aggression, TNA Impact, and indie crossover stars** not yet in the 24-wrestler `ROSTER` (`src/roster.py`) — complementing [missing_90s_stars_sprite_prompts.md](file:///D:/FrontPageSportsProWrestling/docs/missing_90s_stars_sprite_prompts.md).

Every prompt matches the exact **3×5 (15-pose)** layout, lighting, outline weight, proportions, and flat matte chroma-green (`#2d7a47`) background of our existing `assets/*_firepro.png` sheets so every generated PNG drops straight into the game and automatically builds all **7 dedicated 16-frame animation packs** (`grapple16`, `aerial_ground16`, `combat16`, `loco16`, `throws16`, `sell_taunt16`, and `finisher16`).

---

## Exact 3×5 Grid Spec (Matches `src/sprite_32bit.py` 1:1)

* **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
* **Background:** 100% solid flat uniform matte chroma-green **`#2d7a47`** — **NO** grid lines, **NO** borders, **NO** text/numbers, **NO** floor shadows, **NO** gradients
* **Art Style:** Crisp 32-bit arcade / CPS-2 / *Fire Pro Wrestling* hand-shaded pixel art, bold 1–2px dark ink outlines, heroic muscular proportions, consistent character scale across all 15 cells, facing **RIGHT**
* **Exact 15-Cell Pose Map:**
  * **Row 1 (Cols 1–5):** (1) Fighting Idle Guard, (2) Walk Stride A, (3) Walk Stride B, (4) Walk Stride C, (5) Run Stride A
  * **Row 2 (Cols 1–5):** (1) Run Stride B, (2) Punch Windup (fist cocked back), (3) Full Extended Punch, (4) High Standing Big-Boot Kick (right leg extended straight forward), (5) Collar-and-Elbow Grapple Reach (both hands reaching forward, SINGLE wrestler only)
  * **Row 3 (Cols 1–5):** (1) Front-Facing Victory / Overhead Lift (both arms raised high — also used for HUD portrait auto-crop!), (2) Hit Stagger (leaning back recoiling from strike), (3) Airborne Fall (mid-air horizontal tumble), (4) Flat Down on Mat (lying face-up horizontally), (5) Low Kneeling / Push-Up Get-Up Crouch

---

## Tier 1 — WWE Ruthless Aggression Main Eventers

### 1. Brock Lesnar *(2002–2004 The Next Big Thing)*
* **Save as:** `assets/brock_lesnar_firepro.png`
* **Roster Preset:** `id: "lesnar"`, `height: 194`, `speed: 1.06`, `power: 1.30`, `finisher: "F-5"` (`impact`), `ai_style: "powerhouse"`, `color: (218, 52, 52)`

```text
2003 Ruthless Aggression beast powerhouse wrestler (Brock Lesnar style): freakishly massive broad-shouldered 6'3" 295-pound muscular titan with short spiky blonde crew-cut hair, scowling square jaw, huge dark tribal tattoo across upper back and shoulders, black MMA fingerless gloves, plain jet-black wrestling trunks with subtle silver trim, black knee pads and heavy laced black amateur wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 2. Kurt Angle *(2002–2006 Olympic Hero / Wrestling Machine)*
* **Save as:** `assets/kurt_angle_firepro.png`
* **Roster Preset:** `id: "angle"`, `height: 184`, `speed: 1.09`, `power: 1.12`, `finisher: "ANGLE SLAM"` (`impact`), `ai_style: "technical"`, `color: (68, 134, 244)`

```text
2003 Ruthless Aggression Olympic champion wrestler (Kurt Angle style): compact ultra-intense sculpted muscular grappler with a clean shaved bald head, fierce determined jaw, vibrant red/white/royal-blue patriotic stars-and-stripes sleeveless amateur wrestling singlet, white wrist tape, black knee pads and crisp white-and-blue amateur wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 3. Randy Orton *(2004–2008 The Legend Killer)*
* **Save as:** `assets/randy_orton_firepro.png`
* **Roster Preset:** `id: "orton"`, `height: 196`, `speed: 1.06`, `power: 1.12`, `finisher: "RKO"` (`impact`), `ai_style: "dirty_tech"`, `color: (94, 178, 242)`

```text
2006 Ruthless Aggression apex predator wrestler (Randy Orton style): tall lean sculpted 6'5" athletic build with short buzzed dark brown hair, cold intense smirk, detailed black tribal tattoos covering upper arms and forearms, white taped wrists, sleek royal-blue and jet-black wrestling trunks with silver lightning trim, black knee pads and tall laced black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 4. Batista *(2005–2008 The Animal)*
* **Save as:** `assets/batista_firepro.png`
* **Roster Preset:** `id: "batista"`, `height: 198`, `speed: 0.98`, `power: 1.26`, `finisher: "BATISTA BOMB"` (`impact`), `ai_style: "powerhouse"`, `color: (218, 44, 58)`

```text
2005 Ruthless Aggression powerhouse titan (Batista style): towering 6'6" 290-pound shredded bodybuilder with closely cropped dark hair and sharp goatee, iconic black tribal dragon tattoos across biceps and black sun tattoo around belly button, white taped fingers and wrists, crimson-red and black wrestling trunks with metallic silver emblem, black elbow pad, black knee pads and heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 5. Edge *(2006–2008 The Rated-R Superstar)*
* **Save as:** `assets/edge_firepro.png`
* **Roster Preset:** `id: "edge"`, `height: 196`, `speed: 1.07`, `power: 1.08`, `finisher: "SPEAR"` (`impact`), `ai_style: "dirty_tech"`, `color: (224, 52, 74)`

```text
2007 WWE Rated-R Superstar wrestler (Edge style): tall athletic 6'5" frame with wild long wavy dirty-blonde hair, scruffy goatee and intense scheming expression, dark bicep tattoos, white wrist tape, jet-black full-length wrestling tights emblazoned with sharp crimson-red and metallic silver star patterns down both legs, black laced boots with red trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 6. CM Punk *(2008–2009 Straight Edge Superstar)*
* **Save as:** `assets/cm_punk_firepro.png`
* **Roster Preset:** `id: "cmpunk"`, `height: 186`, `speed: 1.08`, `power: 1.04`, `finisher: "GO TO SLEEP"` (`impact`), `ai_style: "technical"`, `color: (242, 202, 48)`

```text
2008 WWE Straight Edge rebel striker (CM Punk style): lean wiry 6'2" martial-arts grappler with slicked-back medium dark hair and trimmed beard, heavily tattooed colorful sleeve arms and chest ink, heavily taped white fists and wrists marked with bold black X emblems, bright yellow and jet-black wrestling trunks with crimson star trim, black knee pads and yellow-and-black kickpads over black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Tier 2 — Iconic 2000s WWE Daredevils, Tag & Heavyweights

### 7. Jeff Hardy *(2001–2008 The Charismatic Enigma)*
* **Save as:** `assets/jeff_hardy_firepro.png`
* **Roster Preset:** `id: "jeff_hardy"`, `height: 186`, `speed: 1.15`, `power: 0.98`, `finisher: "SWANTON BOMB"` (`impact`), `ai_style: "highflyer"`, `color: (154, 96, 248)`

```text
2008 WWE extreme high-flyer (Jeff Hardy style): lean athletic daredevil with wild spiky dark hair streaked with bright electric-purple and cyan highlights, goatee, tight black sleeveless mesh tank top over toned torso, layered neon-purple and cyan striped arm sleeves and fingerless gloves, baggy black cargo pants with silver chain detail and neon accents, chunky black athletic sneakers. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 8. Matt Hardy *(2003–2008 Version 1)*
* **Save as:** `assets/matt_hardy_firepro.png`
* **Roster Preset:** `id: "matt_hardy"`, `height: 188`, `speed: 1.05`, `power: 1.04`, `finisher: "TWIST OF FATE"` (`impact`), `ai_style: "allrounder"`, `color: (72, 148, 242)`

```text
2004 WWE Version 1 brawler-flyer (Matt Hardy style): athletic muscular frame with shoulder-length dark brown hair and goatee, bare muscular torso, black taped wrists and elbow pads, baggy black cargo wrestling pants with electric cobalt-blue geometric side panels and pocket straps, heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 9. Christian *(2005–2009 Captain Charisma)*
* **Save as:** `assets/christian_firepro.png`
* **Roster Preset:** `id: "christian"`, `height: 186`, `speed: 1.07`, `power: 1.02`, `finisher: "KILLSWITCH"` (`impact`), `ai_style: "technical"`, `color: (218, 198, 92)`

```text
2005 WWE/TNA Captain Charisma technician (Christian style): lean toned 6'1" wrestler with short spiky blonde hair and confident grin, white taped wrists, jet-black full-length wrestling tights with bold metallic silver and gold vertical stripe panels and C emblem, black elbow pads and black boots with silver trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 10. Big Show *(2002–2006 World's Largest Athlete)*
* **Save as:** `assets/big_show_firepro.png`
* **Roster Preset:** `id: "big_show"`, `height: 212`, `speed: 0.84`, `power: 1.32`, `finisher: "CHOKESLAM"` (`impact`), `ai_style: "powerhouse"`, `color: (168, 176, 192)`

```text
2004 WWE colossal 7-foot giant (Big Show style): gargantuan 500-pound towering broad-chested super-heavyweight with shaved bald head, thick dark goatee, menacing scowl, matte jet-black one-shoulder-strap sleeveless wrestling singlet leaving one massive shoulder bare, black wrist tape, black knee pads and giant black laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich heavy cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 11. JBL *(2004–2005 Wrestling God)*
* **Save as:** `assets/jbl_firepro.png`
* **Roster Preset:** `id: "jbl"`, `height: 198`, `speed: 0.96`, `power: 1.22`, `finisher: "CLOTHESLINE FROM HELL"` (`impact`), `ai_style: "brawler"`, `color: (238, 192, 54)`

```text
2004 SmackDown heel heavyweight brawler (JBL style): tall burly 6'6" 290-pound Texan powerhouse with slicked-back golden-blonde hair, arrogant sneer, bare muscular chest, white taped wrists, jet-black wrestling trunks emblazoned with crisp white and gold JBL longhorn trim, black elbow pad, black knee pads and shiny black cowboy-cut wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 12. Umaga *(2006–2007 The Samoan Bulldozer)*
* **Save as:** `assets/umaga_firepro.png`
* **Roster Preset:** `id: "umaga"`, `height: 194`, `speed: 0.99`, `power: 1.26`, `finisher: "SAMOAN SPIKE"` (`impact`), `ai_style: "powerhouse"`, `color: (218, 42, 42)`

```text
2007 WWE Samoan monster powerhouse (Umaga style): massive 350-pound fierce barrel-chested Samoan warrior with wild long black hair, bold black Polynesian tribal face paint across cheeks and jaw, extensive black Samoan tribal tattoos across shoulders, chest, and stomach, heavily taped right thumb in black and red tape, jet-black knee-length tribal-trimmed shorts with crimson loincloth flap, taped bare feet. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed painted face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## Tier 3 — Iconic 2000s TNA Impact, ECW & Breakout Stars

### 13. AJ Styles *(2005–2009 The Phenomenal One)*
* **Save as:** `assets/aj_styles_firepro.png`
* **Roster Preset:** `id: "aj_styles"`, `height: 178`, `speed: 1.15`, `power: 1.02`, `finisher: "STYLES CLASH"` (`impact`), `ai_style: "highflyer"`, `color: (54, 142, 246)`

```text
2006 TNA X-Division phenomenal high-flyer (AJ Styles style): sculpted athletic 5'11" wrestler with short spiky brown hair and intense focus, royal-blue fingerless athletic gloves with white accent, vibrant royal-blue and crisp white wrestling trunks with bold blue/white lightning trim, white elbow pad, royal-blue and white kickpads over wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vibrant cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 14. Samoa Joe *(2005–2008 Samoan Submission Machine)*
* **Save as:** `assets/samoa_joe_firepro.png`
* **Roster Preset:** `id: "samoa_joe"`, `height: 188`, `speed: 1.05`, `power: 1.22`, `finisher: "MUSCLE BUSTER"` (`impact`), `ai_style: "brawler"`, `color: (224, 52, 52)`

```text
2006 TNA undefeated powerhouse striker (Samoa Joe style): thick hard-hitting 285-pound athletic Samoan fighter with short spiky dark hair, intense mean scowl, white taped wrists, signature half-crimson-red and half-jet-black split MMA-style wrestling shorts with gold trim, black knee pads and crisp white athletic ankle tape over black low-cut combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 15. Bobby Lashley *(2006–2007 The All Mighty)*
* **Save as:** `assets/bobby_lashley_firepro.png`
* **Roster Preset:** `id: "lashley"`, `height: 192`, `speed: 1.06`, `power: 1.26`, `finisher: "DOMINATOR"` (`impact`), `ai_style: "powerhouse"`, `color: (218, 178, 56)`

```text
2007 WWE/ECW chiseled powerhouse athlete (Bobby Lashley style): ultra-muscular 6'3" 275-pound shredded bodybuilder with shaved bald head, bright white athletic headband across forehead, fierce focused expression, white wrist tape, navy-blue and gold trimmed MMA-style compression trunks, black knee pads and black-and-white amateur wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 16. Shelton Benjamin *(2004–2008 The Gold Standard)*
* **Save as:** `assets/shelton_benjamin_firepro.png`
* **Roster Preset:** `id: "shelton"`, `height: 188`, `speed: 1.14`, `power: 1.06`, `finisher: "PAYDIRT"` (`impact`), `ai_style: "highflyer"`, `color: (246, 206, 52)`

```text
2008 WWE Gold Standard athletic technician (Shelton Benjamin style): chiseled 6'2" explosive athlete with closely cropped bleached platinum-blonde hair, confident smirk, gleaming metallic gold and jet-black athletic wrestling trunks with bold black geometric side panels, gold-and-black wrist bands, black knee pads and metallic gold wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and shimmering cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 17. Carlito *(2005–2006 Caribbean Cool)*
* **Save as:** `assets/carlito_firepro.png`
* **Roster Preset:** `id: "carlito"`, `height: 184`, `speed: 1.09`, `power: 1.02`, `finisher: "BACKSTABBER"` (`impact`), `ai_style: "allrounder"`, `color: (54, 212, 224)`

```text
2005 WWE Caribbean Cool superstar (Carlito style): athletic muscular build with a big iconic curly dark brown afro and trimmed goatee, cocky smile, white wrist tape, vibrant turquoise-blue, sunny yellow, and jet-black wrestling tights with tropical flame accents down the sides, black knee pads and turquoise-trimmed white wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and bright cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

### 18. MVP — Montel Vontavious Porter *(2007–2008 Ballin')*
* **Save as:** `assets/mvp_firepro.png`
* **Roster Preset:** `id: "mvp"`, `height: 192`, `speed: 1.04`, `power: 1.10`, `finisher: "PLAYMAKER"` (`impact`), `ai_style: "allrounder"`, `color: (232, 66, 54)`

```text
2007 SmackDown franchise superstar (MVP style): tall athletic 6'3" build with tight dark cornrow braids and sharp goatee, cocky grin, full-body vibrant crimson-red, jet-black, and metallic gold athletic superhero-style wrestling jumpsuit with bold armored chevron stripes across the chest and sleeves, white athletic arm sleeve with gold trim, black-and-gold laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vivid cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## How to Drop Any 2000s Legend Into the Game (Instant 7×16-Frame Upgrade!)

Save your generated PNG to `assets/<name>_firepro.png`, add the roster dictionary to `src/roster.py`, and run:

```powershell
# Automatically synthesize all 7 dedicated 16-frame packs (112 crisp frames!) for your new legend:
.venv\Scripts\python.exe src\grapple16_synth.py --ids lesnar
.venv\Scripts\python.exe src\aerial_ground16_synth.py --ids lesnar
.venv\Scripts\python.exe src\generate_all_16frame_packs.py --ids lesnar
```

`src/sprite_32bit.py` will automatically discover all 7 sheets, generate the 32-bit HUD headshot, and build the wrestler's cached 32-bit atlas on next launch!
