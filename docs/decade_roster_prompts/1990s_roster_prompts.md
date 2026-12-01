# 1990s Wrestling Legends — 32-Bit Arcade Sprite Sheet Prompts

10 iconic 1990s WWF, WCW & ECW legends **not currently in `src/roster.py`** (curated top-10 shortlist complementing `docs/missing_90s_stars_sprite_prompts.md`).

Every prompt matches the exact **3×5 (15-pose)** layout, 32-bit CPS-2 / *Fire Pro Wrestling* pixel art aesthetic, proportions, and flat matte chroma-green (`#2d7a47`) background of `assets/*_firepro.png` so each sheet drops directly into `src/sprite_32bit.py`.

## Generation Spec
- **Aspect Ratio / Resolution:** `16:9` (e.g. `1408×768` or `2048×1152`)
- **Background:** 100% solid flat uniform matte chroma-green `#2d7a47` (no grid lines, boxes, text, or ground shadows)
- **Optional `angles16` Follow-Up:** Attach the generated `assets/<slug>_firepro.png` with the `angles16` template at the bottom of this file to generate `assets/<slug>_angles16.png`.

---

## 1. The Undertaker *(1995 Classic Deadman)*
- **Save as:** `assets/undertaker_firepro.png`
- **Roster Preset:** `id: "undertaker"`, `name: "THE UNDERTAKER"`, `nickname: "THE DEADMAN"`, `height: 206`, `speed: 0.94`, `power: 1.24`, `finisher: "TOMBSTONE PILEDRIVER"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "super_heavy"`, `color: (154, 86, 232)`

```text
1995 WWF Deadman pro wrestler (The Undertaker style): towering 6'10" muscular gothic heavyweight with pale complexion, long wet dark brown hair falling past shoulders, intense grim expression, sleeveless matte black singlet over dark charcoal tights, signature purple leather gloves and purple boot spats over tall black boots, tattooed forearms. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 2. Kane *(1998 Debut Big Red Machine)*
- **Save as:** `assets/kane_firepro.png`
- **Roster Preset:** `id: "kane"`, `name: "KANE"`, `nickname: "BIG RED MACHINE"`, `height: 208`, `speed: 0.92`, `power: 1.28`, `finisher: "CHOKESLAM"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (226, 36, 36)`

```text
1998 WWF Big Red Machine masked monster wrestler (debut Kane style): towering 7-foot broad-shouldered powerhouse wearing an iconic red and black full leather wrestling mask with long dark brown hair flowing out the back, asymmetric crimson-red and jet-black full bodysuit with one bare muscular arm and one long black sleeve, black leather glove on one hand, black knee pads and heavy black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 3. Triple H *(1998–1999 Attitude Era / DX)*
- **Save as:** `assets/triple_h_firepro.png`
- **Roster Preset:** `id: "triple_h"`, `name: "TRIPLE H"`, `nickname: "THE GAME"`, `height: 194`, `speed: 1.02`, `power: 1.16`, `finisher: "PEDIGREE"` (`impact`), `ai_style: "brawler"`, `alignment: "heel"`, `weight_class: "heavy"`, `color: (94, 224, 72)`, `preserve_bright_green: True`

```text
1998 Attitude Era pro wrestler (Triple H style): heavily muscled 6'4" brawler with long straight golden-blonde hair, scowling intense face, black elbow pads, white taped wrists, jet-black wrestling tights with metallic silver and bright neon-lime side stripe accents, black knee pads and tall laced black wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 4. Mankind *(1998 Hardcore Icon)*
- **Save as:** `assets/mankind_firepro.png`
- **Roster Preset:** `id: "mankind"`, `name: "MANKIND"`, `nickname: "HARDCORE LEGEND"`, `height: 188`, `speed: 0.96`, `power: 1.12`, `finisher: "MANDIBLE CLAW"` (`submission`), `ai_style: "brawler"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (186, 134, 82)`

```text
1998 Attitude Era hardcore brawler (Mankind style): stocky rugged heavyweight wearing a stitched dark brown leather face mask with wild shoulder-length dark brown hair and beard peeking beneath, wrinkled off-white button-up dress shirt with rolled-up sleeves and a crooked red-and-black necktie, baggy black sweatpants, white taped fingers on right hand, scuffed black leather combat boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 5. Goldberg *(1998 WCW Undefeated Streak)*
- **Save as:** `assets/goldberg_firepro.png`
- **Roster Preset:** `id: "goldberg"`, `name: "GOLDBERG"`, `nickname: "WHO'S NEXT?!"`, `height: 194`, `speed: 1.04`, `power: 1.28`, `finisher: "JACKHAMMER"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (216, 224, 236)`

```text
1998 WCW undefeated powerhouse wrestler (Bill Goldberg style): massively thick-necked muscular 6'4" juggernaut with shaved bald head, trimmed dark goatee, fierce snarling brow, large black tribal bicep tattoo on left shoulder, bare tanned torso, black MMA-style fingerless gloves, plain jet-black wrestling trunks, black knee pads and heavy laced black boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 6. Big Van Vader *(1994 WCW / WWF Mastodon)*
- **Save as:** `assets/vader_firepro.png`
- **Roster Preset:** `id: "vader"`, `name: "VADER"`, `nickname: "THE MASTODON"`, `height: 198`, `speed: 0.90`, `power: 1.30`, `finisher: "VADER BOMB"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (220, 32, 42)`

```text
1994 WCW/WWF monster super-heavyweight (Big Van Vader style): colossal 440-pound barrel-chested juggernaut wearing an iconic black and crimson leather wrestling mask with strapped snout over his face, sleeveless black and bright red criss-cross strap singlet with large red V emblem on chest, red elbow pads, black fingerless leather gloves, black knee pads and tall black boots with red laces. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed masked face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 7. The British Bulldog *(1992 SummerSlam Wembley Era)*
- **Save as:** `assets/british_bulldog_firepro.png`
- **Roster Preset:** `id: "bulldog"`, `name: "BRITISH BULLDOG"`, `nickname: "DAVEY BOY SMITH"`, `height: 186`, `speed: 1.00`, `power: 1.20`, `finisher: "RUNNING POWERSLAM"` (`impact`), `ai_style: "powerhouse"`, `alignment: "face"`, `weight_class: "heavy"`, `color: (224, 52, 68)`

```text
1992 WWF British Bulldog powerhouse wrestler (Davey Boy Smith style): ultra-muscular thick-chested powerhouse with long braided light-brown hair adorned with tiny red, white, and blue beads, clean-shaven heroic jaw, bright red/white/blue Union Jack flag long wrestling tights, white wrist tape, white knee pads and white laced boots with red trim. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed face for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 8. Bam Bam Bigelow *(1994 Beast from the East)*
- **Save as:** `assets/bam_bam_firepro.png`
- **Roster Preset:** `id: "bambam"`, `name: "BAM BAM BIGELOW"`, `nickname: "BEAST FROM THE EAST"`, `height: 196`, `speed: 0.96`, `power: 1.24`, `finisher: "DIVING HEADBUTT"` (`impact`), `ai_style: "powerhouse"`, `alignment: "heel"`, `weight_class: "super_heavy"`, `color: (248, 124, 34)`

```text
1994 WWF super-heavyweight agile monster (Bam Bam Bigelow style): massive 390-pound broad barrel-chested wrestler with a bald head covered in iconic black flame tattoos, dark goatee, sleeveless black singlet emblazoned with bright blazing orange and yellow fire flames across the torso and legs, black wrist tape, black knee pads and heavy black boots with orange flame accents. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed tattooed head for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 9. Rey Mysterio Jr. *(1997 WCW Halloween Havoc Cruiserweight)*
- **Save as:** `assets/rey_mysterio_firepro.png`
- **Roster Preset:** `id: "rey"`, `name: "REY MYSTERIO JR."`, `nickname: "MASTER OF THE 619"`, `height: 168`, `speed: 1.18`, `power: 0.90`, `finisher: "HURRICANRANA"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (176, 86, 244)`

```text
1997 WCW high-flying luchador wrestler (Rey Mysterio Jr. style): compact agile cruiserweight wearing an ornate vibrant purple and metallic gold traditional Mexican lucha libre mask with bold winged eye cutouts, matching sleek purple and gold long-sleeve phantom-style bodysuit with gold cross accents, white wrist tape and shiny gold wrestling boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and vivid cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
Row 1 (left to right): 1. standing fighting idle guard, 2. walk stride frame 1, 3. walk stride frame 2, 4. walk stride frame 3, 5. running forward stride 1.
Row 2 (left to right): 1. running forward stride 2, 2. punch windup with rear fist pulled back, 3. full extended forward punch, 4. high standing big-boot kick extending front leg straight right, 5. collar-and-elbow grapple stance with both hands reaching forward (single wrestler only).
Row 3 (left to right): 1. front-facing standing pose with both arms raised high overhead (clear unobstructed luchador mask for headshot), 2. hit recoil staggering backward, 3. mid-air airborne fall pose leaning back with arms/legs out, 4. lying flat face-up horizontally on back, 5. low kneeling on one knee bracing hands toward floor to get up.
```

---

## 10. Eddie Guerrero *(1997 WCW Latino Heat)*
- **Save as:** `assets/eddie_guerrero_firepro.png`
- **Roster Preset:** `id: "eddie"`, `name: "EDDIE GUERRERO"`, `nickname: "LATINO HEAT"`, `height: 176`, `speed: 1.12`, `power: 1.02`, `finisher: "FROG SPLASH"` (`impact`), `ai_style: "highflyer"`, `alignment: "face"`, `weight_class: "cruiser"`, `color: (242, 74, 52)`

```text
1997 WCW charismatic technical high-flyer (Eddie Guerrero style): compact sculpted muscular build with dark wavy 90s mullet hair and intense expressive face, bare tanned chest, white wrist tape, black wrestling tights decorated with bright crimson-red and gold flame stripes down the sides, black knee pads and gleaming black-and-gold laced boots. 32-bit arcade fighting game sprite sheet in crisp Fire Pro Wrestling / Capcom CPS-2 pixel art style with bold dark outlines and rich muscular cel-shading. Exact 3 rows by 5 columns grid of 15 evenly spaced, non-overlapping full-body sprites of the SAME SINGLE WRESTLER facing RIGHT on a 100% solid flat matte chroma-green background (#2d7a47). NO grid lines, NO boxes, NO borders, NO text, NO numbers, NO ground shadows, NO extra wrestlers. Consistent body height and proportions across all 15 frames:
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
