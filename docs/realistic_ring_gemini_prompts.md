# Realistic Wrestling Ring Prompts for Gemini (With Real Logos)

Ready-to-paste Gemini prompts + exact-geometry **drop-in sample reference images** matched 1:1 to [ring.py](file:///D:/FrontPageSportsProWrestling/src/ring.py) (`1280×720` / `16:9` layout, `MAT_TL=(242,212)` to `MAT_BR=(1162,506)`, front apron `y=506..610`).

---

## Which Sample Image Should You Drop Into Gemini?

We exported **4 exact-geometry reference samples** straight from our game engine into `docs/ring_samples/`:

| Sample Image to Drop Into Gemini | Size | When to Use It |
| :--- | :--- | :--- |
| **[sample_1_empty_ring_plate_16x9.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_1_empty_ring_plate_16x9.png)** *(Recommended!)* | `1280×720` (`16:9`) | **Best all-in-one drop-in!** Shows the exact empty ring mat trapezoid, front apron skirt, ringside floor mats, and steel steps — **NO ropes, posts, or wrestlers** so our engine can still layer animated flexing ropes, corner posts, turnbuckles, mat bounce, steel cage, and depth-sorted wrestlers cleanly on top. |
| **[sample_3_flat_apron_banner_template.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_3_flat_apron_banner_template.png)** | `1044×104` (`~10:1`) | Drop in when generating a **standalone flat front apron vinyl skirt** with crisp real logos (zero perspective distortion). |
| **[sample_4_flat_canvas_mat_template.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_4_flat_canvas_mat_template.png)** | `1024×1024` (`1:1`) | Drop in when generating a **standalone flat top-down ring canvas mat** (gold circle shows ideal center logo size so it stays cleanly inside the ropes). |
| **[sample_2_full_ring_with_ropes_16x9.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_2_full_ring_with_ropes_16x9.png)** | `1280×720` (`16:9`) | Optional reference if you want Gemini to see how the **complete in-game frame** (ropes, posts, commentators, crowd, announce table) looks together — best for full concept art rather than a drop-in layer. |

### The #1 Hack for 100% Authentic Real Logos in Gemini
Attach **TWO images** in the same Gemini message:
1. **Image 1 (Layout Lock):** [sample_1_empty_ring_plate_16x9.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_1_empty_ring_plate_16x9.png) (or `sample_3` / `sample_4` for flat textures), **AND**
2. **Image 2 (Official Logo):** A clean real PNG of the actual show/company logo (WWF, WCW Nitro, ECW, WrestleMania, Royal Rumble, etc.).

Gemini will lock onto our exact ring geometry from **Image 1** and screen-print the real logo from **Image 2** cleanly onto the canvas fabric and vinyl apron — with zero misspelled letters!

---

## Workflow A — All-in-One 16:9 Realistic Ring Plates *(Attach `sample_1_empty_ring_plate_16x9.png`)*

Drop **[sample_1_empty_ring_plate_16x9.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_1_empty_ring_plate_16x9.png)** *(+ optional real logo PNG)* into Gemini, then copy-paste any arena prompt below.

---

### 1. Classic WWF *(1993 Golden Era — Block Logo)*
* **Save output as:** `assets/ring_classic_wwf.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, dark ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a photorealistic 1993 live TV broadcast photograph of an empty Classic WWF wrestling ring in a packed dimly lit arena:
- Ring Canvas Mat: realistic stretched heavy woven slate-grey/pale-blue cotton wrestling canvas with fine fabric texture, faint boot scuffs, realistic corner seams, bright overhead stadium spotlight falloff, royal-blue perimeter canvas border, and the authentic classic 1990s yellow-and-black block "WWF" (World Wrestling Federation) championship logo screen-printed dead-center on the canvas with natural woven fabric grain showing through the ink (if a second logo image is attached, print that exact logo).
- Front Ring Apron: heavy draped royal-blue satin-vinyl ring skirt with realistic vertical tension folds, stitched top hem, bright spotlight highlight along the top edge, and a large crisp classic yellow-and-black block "WWF" logo centered across the front flanked by bold "WORLD WRESTLING FEDERATION" arena banner lettering.
- Ringside & Crowd: realistic dark royal-blue padded rubber ringside floor mats with subtle scuffs, brushed galvanized steel ring steps tucked at the left corner, and dimly lit packed 1990s arena crowd bokeh in the top 28% bathed in hazy overhead spotlight beams.
- CRITICAL EXCLUSIONS (keep exact layering for our game engine): EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO text overlays. Maintain the exact 16:9 perspective and ring bounds of the attached template.
```

---

### 2. WWF Attitude Era — RAW IS WAR *(1998 — Scratch Logo)*
* **Save output as:** `assets/ring_raw_attitude.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a gritty, photorealistic 1998 live TV broadcast photograph of an empty WWF Attitude Era RAW IS WAR wrestling ring:
- Ring Canvas Mat: realistic stretched light steel-grey woven wrestling canvas with subtle scuff marks, realistic overhead arena haze and spotlight glow, deep crimson-red perimeter trim border, and a crisp distressed white-and-red 1998 WWF Attitude scratch logo printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: matte jet-black heavy draped vinyl ring skirt with realistic creases, crimson-red top piping, and huge bold metallic red-and-white "RAW IS WAR" lettering centered across the front apron flanked by white Attitude scratch "WWF" logos.
- Ringside & Crowd: scuffed charcoal-black padded ringside safety mats, scarred steel ring steps at left, and a smoky dark 1998 Attitude Era arena crowd with crimson stage rim lighting and camera flashes in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO TV chyrons. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 3. WCW Monday Nitro *(1997)*
* **Save output as:** `assets/ring_wcw_nitro.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a photorealistic 1997 TNT broadcast photograph of an empty WCW Monday Nitro wrestling ring:
- Ring Canvas Mat: realistic stretched pale steel-blue woven wrestling canvas with fine canvas texture, crisp overhead broadcast lighting, black perimeter border, and the authentic 1997 metallic silver, blue, and gold "WCW MONDAY NITRO" logo screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: heavy jet-black draped vinyl ring skirt with realistic vertical folds, gleaming gold top trim stripe, and huge metallic gold-and-chrome "WCW" and "MONDAY NITRO" broadcast logos printed cleanly across the front apron.
- Ringside & Crowd: dark slate-black padded rubber ringside mats reflecting subtle blue-and-gold arena spotlight glow, brushed steel ring steps on the left, and a packed dimly lit 1997 arena crowd with blue/gold volumetric lighting in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO HUD overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 4. ECW Arena *(1996 South Philly Bingo Hall)*
* **Save output as:** `assets/ring_ecw_arena.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a raw, gritty, photorealistic 1996 handheld/broadcast photograph of an empty ECW Arena wrestling ring in South Philadelphia:
- Ring Canvas Mat: heavily scuffed, battle-worn off-white raw cotton wrestling canvas with realistic boot marks, chalk dust, subtle tape seams, stark overhead industrial spotlight glare, black outer trim, and a gritty crimson-red, white, and black distressed "ECW EXTREME CHAMPIONSHIP WRESTLING" barbed-wire logo printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: matte jet-black heavy vinyl ring skirt with realistic wear and creases, crimson-red top edge stripe, and bold distressed crimson, yellow, and white "ECW" stencil logos printed across the apron.
- Ringside & Crowd: worn dark grey concrete/thin black rubber ringside floor, dented raw galvanized steel ring steps at left, and a dark smoky packed cult-fan crowd pressed tightly near the guardrails in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO text overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 5. WWF WrestleMania *(Classic Grandest Stage)*
* **Save output as:** `assets/ring_wrestlemania.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a grand, photorealistic 1990s stadium PPV broadcast photograph of an empty WWF WrestleMania wrestling ring:
- Ring Canvas Mat: bright crisp ivory-white heavy woven wrestling canvas illuminated by dramatic golden stadium spotlights, royal-blue perimeter trim border, and an iconic gleaming metallic gold, royal-blue, and crimson beveled "WRESTLEMANIA" starburst logo screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: luxurious deep royal-blue draped satin-vinyl apron skirt with gleaming gold top trim piping, realistic folds, and a huge crisp metallic gold-and-white "WRESTLEMANIA" championship marquee logo centered across the front with gold star accents.
- Ringside & Crowd: rich dark navy padded ringside floor mats catching warm golden spotlight reflections, gleaming steel ring steps at left, and a massive dimly lit stadium crowd sparkling with camera flashes and golden volumetric beams in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 6. WWF Royal Rumble *(1993–1995 Classic)*
* **Save output as:** `assets/ring_royal_rumble.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a photorealistic 1990s PPV broadcast photograph of an empty WWF Royal Rumble wrestling ring:
- Ring Canvas Mat: crisp cool slate-blue woven wrestling canvas with realistic fabric weave, faint boot marks, bright arena spotlights, bold crimson-red perimeter canvas border, and a classic royal-blue, crimson, and metallic gold "ROYAL RUMBLE" championship medallion logo printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: deep crimson-red heavy draped vinyl apron with royal-blue top edge stripe, realistic vertical fabric folds, and huge bold metallic gold-and-white "ROYAL RUMBLE" banner lettering centered cleanly across the front apron.
- Ringside & Crowd: dark navy padded ringside safety mats with subtle crimson-and-blue lighting reflection, steel ring steps at left, and a packed winter PPV arena crowd with blue/red spotlights in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 7. WWF SummerSlam *(1990s Neon Beach Classic)*
* **Save output as:** `assets/ring_summerslam.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a vibrant, photorealistic 1990s PPV broadcast photograph of an empty WWF SummerSlam wrestling ring:
- Ring Canvas Mat: bright pale aqua-tinted white woven wrestling canvas with realistic fabric texture, bright overhead spotlight sheen, turquoise-teal perimeter border, and a bold 1990s retro neon hot-pink, yellow, and teal "SUMMERSLAM" starburst logo screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: vibrant electric-teal draped vinyl ring skirt with realistic vertical folds, hot-pink and yellow top binding trim, and a huge crisp neon yellow-and-magenta "SUMMERSLAM" logo centered across the front apron.
- Ringside & Crowd: deep teal-navy padded ringside floor mats reflecting turquoise and magenta arena lights, steel steps at left, and a packed electric 1990s arena crowd in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 8. WCW Starrcade *(1997 Granddaddy of Them All)*
* **Save output as:** `assets/ring_starrcade.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a prestigious, photorealistic 1997 PPV broadcast photograph of an empty WCW Starrcade wrestling ring:
- Ring Canvas Mat: cool steel-silver woven wrestling canvas with crisp overhead spotlight falloff, subtle woven grain, midnight-navy perimeter border, and a gleaming silver, navy, and gold "WCW STARRCADE" starburst logo screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: deep midnight-navy draped satin-vinyl apron skirt with realistic folds, silver-and-gold top piping, starry cosmic accent motif, and huge crisp chrome-and-gold "STARRCADE" lettering flanked by classic WCW emblems.
- Ringside & Crowd: dark navy padded ringside mats with crisp silver-blue lighting glare, steel ring steps at left, and a packed grand PPV crowd under royal-blue volumetric beams in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 9. WCW Halloween Havoc *(1997 Haunted Classic)*
* **Save output as:** `assets/ring_halloween_havoc.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into an atmospheric, photorealistic 1997 PPV broadcast photograph of an empty WCW Halloween Havoc wrestling ring:
- Ring Canvas Mat: moody smoky grey-violet stretched wrestling canvas with subtle scuffing, dramatic orange-and-purple arena spotlight glow, burnt-orange perimeter trim border, and a vivid glowing orange, purple, and slime-green "HALLOWEEN HAVOC" jack-o'-lantern logo screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: jet-black draped vinyl ring skirt with realistic vertical creases, fiery orange and purple top trim, and huge glowing orange-and-green "WCW HALLOWEEN HAVOC" haunted lettering flanked by grinning jack-o'-lantern emblems.
- Ringside & Crowd: dark obsidian-purple padded ringside safety mats reflecting eerie orange spotlight mist, steel steps at left, and a smoky dimly lit Halloween PPV arena crowd bathed in purple/orange haze in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

### 10. WWF Survivor Series *(1990s Fall Classic)*
* **Save output as:** `assets/ring_survivor_series.png`

```text
Using the attached reference image as an EXACT 1:1 geometry, perspective, and layout lock (keep the ring canvas trapezoid edges, front apron height and position, left steel steps, ringside floor mats, and 16:9 framing in the exact same pixel coordinates), upgrade the entire scene into a dramatic, photorealistic 1990s PPV broadcast photograph of an empty WWF Survivor Series wrestling ring:
- Ring Canvas Mat: cool charcoal-tinted light grey woven wrestling canvas with crisp overhead arena spotlight sheen, fine canvas grain, deep crimson perimeter trim border, and a bold metallic crimson, black, and gold "SURVIVOR SERIES" shield emblem screen-printed dead-center on the canvas (if a second logo image is attached, print that exact logo).
- Front Ring Apron: jet-black heavy draped vinyl apron skirt with realistic tension creases, crimson-and-gold top edge stripe, and huge bold metallic white-and-gold "SURVIVOR SERIES" broadcast lettering centered across the front.
- Ringside & Crowd: dark charcoal padded ringside safety mats with subtle crimson arena reflections, steel steps at left, and a packed dramatic PPV crowd bathed in crimson-and-white beams in the top 28%.
- CRITICAL EXCLUSIONS: EMPTY ring with NO ring ropes, NO corner posts, NO turnbuckle pads, NO wrestlers, NO referee, NO announce table, NO overlays. Match the exact 16:9 perspective and ring coordinates of the attached template.
```

---

## Workflow B — Separate Flat Textures *(Zero Perspective Error!)*

If Gemini ever shifts the trapezoid angle slightly on Workflow A, generate the **flat mat** and **flat apron** separately — our engine can perspective-warp a flat canvas 100% mathematically onto `MAT_TL/TR/BL/BR`!

### Flat Top-Down Canvas Mat *(Attach `sample_4_flat_canvas_mat_template.png` + optional logo PNG)*
```text
Using the attached square layout guide as an exact 90-degree flat top-down orthographic reference (zero perspective tilt), generate a photorealistic 1:1 top-down texture of a real professional wrestling ring canvas mat for [SHOW NAME — e.g., 1993 Classic WWF]:
- Replace the flat guide fills with realistic stretched heavy woven cotton wrestling canvas, natural fabric grain, faint boot scuff marks, subtle stitched seam lines, bright overhead stadium spotlight center glow, and outer border trim in [BORDER COLOR].
- Inside the center logo zone shown by the guide circle (remove the guide circle itself), screen-print the crisp authentic [REAL LOGO DESCRIPTION / attached Image 2 logo] with subtle fabric weave showing through the ink.
- Completely flat 90-degree top-down texture filling 100% of the frame edge-to-edge. NO ropes, NO corner posts, NO shadows of ropes, NO wrestlers, NO perspective skew.
```

### Flat Front Apron Skirt Banner *(Attach `sample_3_flat_apron_banner_template.png` + optional logo PNG)*
```text
Using the attached ultra-wide horizontal strip as an exact straight-on flat layout lock (10:1 banner proportion, zero perspective angle), generate a photorealistic draped vinyl wrestling ring apron skirt for [SHOW NAME — e.g., 1997 WCW Monday Nitro]:
- Realistic heavy matte-satin vinyl fabric in [APRON COLOR] with natural vertical tension creases, stitched top edge highlight strip, subtle bottom hem shadow, and crisp screen-printed [REAL APRON LOGO / attached Image 2 logo] centered across the banner.
- Completely flat straight-on horizontal banner filling 100% of the frame edge-to-edge. NO corner posts, NO ropes, NO steps, NO wrestlers, NO perspective tilt.
```

---

## Quick Gemini Tips for Real Logos

1. **Best quality trick:** Attach both `sample_1_empty_ring_plate_16x9.png` **and** a clean PNG of the official show logo in the same prompt — Gemini reproduces real logos cleanly when given a visual reference instead of guessing from text.
2. **If Gemini alters or avoids a trademark acronym:** Spell the letters hyphenated inside quotes (e.g., `bold vintage 1990s printed arena typography spelling the exact block letters "W-W-F"`) or specify `"authentic 1990s retro wrestling TV broadcast set photography"`.
3. **Want to test a full concept look WITH ropes first?** Drop in **[sample_2_full_ring_with_ropes_16x9.png](file:///D:/FrontPageSportsProWrestling/docs/ring_samples/sample_2_full_ring_with_ropes_16x9.png)** instead and delete the `NO ring ropes / NO corner posts` line.
4. **Dropping finished PNGs into the game:** Save any generated ring plates into `assets/ring_<arena_id>.png` (or `assets/ring_<arena_id>_mat.png` + `assets/ring_<arena_id>_apron.png`) and tell Antigravity — we'll wire [ring.py](file:///D:/FrontPageSportsProWrestling/src/ring.py) to auto-discover and composite them beneath our flexing ropes, posts, steel cage, and wrestlers!
