# 1980s Wrestling Legends — 32-Bit Arcade Sprite Sheet Prompts

10 iconic 1980s WWF & NWA territory legends **not currently in `src/roster.py`**.

Every prompt matches the exact **3×5 (15-pose)** layout, 32-bit CPS-2 / *Fire Pro Wrestling* pixel art aesthetic, proportions, and flat matte chroma-green (`#2d7a47`) background of `assets/*_firepro.png` so each sheet drops directly into `src/sprite_32bit.py` and auto-compiles into all 7 animation packs (`grapple16`, `aerial_ground16`, `combat16`, `loco16`, `throws16`, `sell_taunt16`, `finisher16`).

## Generation Spec
- **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
- **Background:** 100% solid flat uniform matte chroma-green `#2d7a47` (no grid lines, boxes, text, or ground shadows)
- **Optional `angles16` Follow-Up:** After generating `assets/<slug>_firepro.png`, attach it as a reference image with the `angles16` template at the bottom of this file to generate `assets/<slug>_angles16.png`.

---

## 1. André the Giant *(1987 WrestleMania III — The Eighth Wonder of the World)*
- **Save as:** `assets/andre_the_giant_firepro.png`
- **Roster Preset:** `id: "andre"`, `name: "ANDRE THE GIANT"`, `nickname: "EIGHTH WONDER"`, `height: 224`, `speed: 0.78`, `power: 1.35`, `finisher: "GIANT ELBOW DROP"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (182, 188, 202)`

```text
1987 Golden Era colossal giant pro wrestler (Andre the Giant style): gargantuan 7'4" 520-pound towering broad-chested titan with thick wavy dark brown hair, heavy stern jaw, massive wide shoulders and thick arms, matte jet-black single-shoulder-strap sleeveless wrestling singlet leaving one huge shoulder bare, black wrist tape and giant laced black wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and heavy muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 2. Ricky "The Dragon" Steamboat *(1987 WrestleMania III)*
- **Save as:** `assets/ricky_steamboat_firepro.png`
- **Roster Preset:** `id: "steamboat"`, `name: "RICKY STEAMBOAT"`, `nickname: "THE DRAGON"`, `height: 180`, `speed: 1.12`, `power: 1.00`, `finisher: "DIVING CROSSBODY"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (232, 62, 54)`

```text
1987 Golden Era martial-arts babyface wrestler (Ricky "The Dragon" Steamboat style): lean sculpted athletic build with medium-length feathered black hair, bright red martial-arts headband tied around forehead with tails behind, intense heroic expression, bare toned torso, white wrist tape, vibrant crimson-red full-length wrestling tights with gold dragon side trim, white knee pads and white wrestling boots with red stripes. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 3. Dusty Rhodes *(1985 NWA / 1989 Common Man — The American Dream)*
- **Save as:** `assets/dusty_rhodes_firepro.png`
- **Roster Preset:** `id: "dusty"`, `name: "DUSTY RHODES"`, `nickname: "AMERICAN DREAM"`, `height: 188`, `speed: 0.97`, `power: 1.16`, `finisher: "BIONIC ELBOW"` (`impact`), `ai_style: "brawler"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (246, 212, 48)`

```text
1989 Golden Era charismatic blue-collar brawler (Dusty Rhodes style): broad burly barrel-chested 290-pound common-man physique with curly bleached-blonde hair, fiery charismatic expression, black elbow pad on right arm, white wrist tape, iconic jet-black wrestling trunks covered in bright yellow polka dots, black knee pads and laced black wrestling boots with yellow trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 4. The Iron Sheik *(1984 Classic WWF Champion)*
- **Save as:** `assets/iron_sheik_firepro.png`
- **Roster Preset:** `id: "sheik"`, `name: "THE IRON SHEIK"`, `nickname: "IRANIAN OLYMPIAN"`, `height: 184`, `speed: 0.96`, `power: 1.16`, `finisher: "CAMEL CLUTCH"` (`submission`), `ai_style: "dirty_tech"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (218, 44, 52)`

```text
1984 Golden Era heel Olympic grappler (The Iron Sheik style): thick powerful barrel-chested 260-pound wrestler with shaved bald head, iconic thick curled black handlebar mustache, fierce scowling brow, hairy muscular chest, white taped wrists, bright crimson-red classic wrestling trunks with gold belt trim, and iconic white leather curled-toe Persian wrestling boots with red laces. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 5. Sgt. Slaughter *(1984 Real American Hero Drill Sergeant)*
- **Save as:** `assets/sgt_slaughter_firepro.png`
- **Roster Preset:** `id: "slaughter"`, `name: "SGT. SLAUGHTER"`, `nickname: "DRILL INSTRUCTOR"`, `height: 194`, `speed: 0.95`, `power: 1.18`, `finisher: "COBRA CLUTCH"` (`submission`), `ai_style: "brawler"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (158, 168, 92)`

```text
1984 Golden Era military drill-sergeant heavyweight wrestler (Sgt. Slaughter style): towering broad-shouldered 6'4" 310-pound tough brawler with short military flat-top haircut, prominent square jaw, fierce shouting expression, sleeveless black combat tank top, black leather fingerless gloves, tan-and-brown desert camouflage military trousers with black belt (avoid green camo so it stays distinct from chroma-green background) and tall polished black army combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 6. Jimmy "Superfly" Snuka *(1983 Madison Square Garden High-Flyer)*
- **Save as:** `assets/jimmy_snuka_firepro.png`
- **Roster Preset:** `id: "snuka"`, `name: "JIMMY SNUKA"`, `nickname: "THE SUPERFLY"`, `height: 182`, `speed: 1.12`, `power: 1.06`, `finisher: "SUPERFLY SPLASH"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (238, 168, 56)`

```text
1983 Golden Era Fijian high-flying wrestler (Jimmy "Superfly" Snuka style): ultra-muscular shredded tanned athletic build with wild voluminous curly black shoulder-length hair, intense fearless expression, bare muscular torso, white athletic tape around wrists and ankles, golden-tan and black leopard-print wrestling trunks, and classic barefoot wrestling stance with white taped ankles. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 7. Junkyard Dog *(1985 Classic Crowd Favorite — JYD)*
- **Save as:** `assets/junkyard_dog_firepro.png`
- **Roster Preset:** `id: "jyd"`, `name: "JUNKYARD DOG"`, `nickname: "JYD"`, `height: 190`, `speed: 0.99`, `power: 1.18`, `finisher: "THUMP POWERSLAM"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (236, 56, 56)`

```text
1985 Golden Era beloved powerhouse brawler (Junkyard Dog style): broad heavily built 280-pound muscular Black heavyweight with short cropped afro and thick dark mustache, big charismatic smile, bare powerful torso, white wrist tape, vibrant crimson-red wrestling tights with white side stripes and bold white waistband trim, white knee pads and red-and-white laced wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 8. Harley Race *(1983 NWA 8-Time World Champion)*
- **Save as:** `assets/harley_race_firepro.png`
- **Roster Preset:** `id: "harley"`, `name: "HARLEY RACE"`, `nickname: "HANDSOME HARLEY"`, `height: 186`, `speed: 0.98`, `power: 1.16`, `finisher: "DIVING HEADBUTT"` (`impact`), `ai_style: "brawler"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (196, 166, 72)`

```text
1983 NWA territory world champion tough brawler (Harley Race style): rugged thick-necked 250-pound powerhouse with short wavy dark brown hair, iconic thick mutton-chop sideburns and bushy mustache, weathered mean scowl, broad barrel chest, white taped wrists, classic plain jet-black wrestling trunks with gold trim, black knee pads and old-school black laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 9. King Kong Bundy *(1986 WrestleMania 2 — The Walking Condominium)*
- **Save as:** `assets/king_kong_bundy_firepro.png`
- **Roster Preset:** `id: "bundy"`, `name: "KING KONG BUNDY"`, `nickname: "FIVE COUNT"`, `height: 196`, `speed: 0.84`, `power: 1.28`, `finisher: "AVALANCHE SPLASH"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (146, 156, 178)`

```text
1986 Golden Era massive super-heavyweight monster (King Kong Bundy style): colossal 6'4" 458-pound round barrel-chested juggernaut with completely shaved gleaming bald head, scowling intimidating face, sleeveless matte jet-black wrestling singlet covering wide torso, black wrist tape, black knee pads and heavy black wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and heavy cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 10. Tito Santana *(1985 Classic Intercontinental Champion)*
- **Save as:** `assets/tito_santana_firepro.png`
- **Roster Preset:** `id: "tito"`, `name: "TITO SANTANA"`, `nickname: "ARRIBA!"`, `height: 186`, `speed: 1.08`, `power: 1.02`, `finisher: "FLYING FOREARM"` (`impact`), `ai_style: "allrounder"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (236, 78, 62)`

```text
1985 Golden Era fiery workhorse babyface wrestler (Tito Santana style): athletic muscular 6'2" build with classic wavy dark brown 80s hair, clean-shaven heroic face, bare tanned chest, white wrist tape, crisp snow-white wrestling trunks with bold red and gold chevron side accents, white knee pads and bright crimson-red laced wrestling boots with white trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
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
