# Batch 06: Realistic Championship Title Belts

Prompts and reference images for five realistic championship belts:

| # | Belt | Game key | Blockout to attach | Save output as |
| :- | :--- | :--- | :--- | :--- |
| 1 | WWF Heavyweight (Winged Eagle) | `WORLD` | `ref_wwf_heavyweight_blockout.png` | `assets\belts\belt_wwf_heavyweight.png` |
| 2 | WWF Intercontinental (classic oval) | `IC` | `ref_wwf_intercontinental_blockout.png` | `assets\belts\belt_wwf_intercontinental.png` |
| 3 | WWF Tag Team (classic crest) | `TAG` | `ref_wwf_tag_team_blockout.png` | `assets\belts\belt_wwf_tag_team.png` |
| 4 | WCW World Heavyweight ("Big Gold") | `WCW` | `ref_wcw_heavyweight_blockout.png` | `assets\belts\belt_wcw_heavyweight.png` |
| 5 | nWo World Heavyweight (spray-painted) | `NWO` | `ref_nwo_heavyweight_blockout.png` | `assets\belts\belt_nwo_heavyweight.png` |

> **Note:** the game does not load belt images yet. It still draws belts in code (`draw_championship_belt` in `src/career_mode.py`), and it only has the `WORLD`, `IC` and `TAG` belts. The `WCW` and `NWO` keys in the table are new. Generate the images first; using them in the game needs a small code change.

## What's in this folder

- **`ref_<belt>_blockout.png`** (1536x640, magenta `#FF00FF` background): a flat colour blockout of the belt.
  - It shows the strap shape, where the plates go, how big they are relative to each other, and which colour goes where.
  - **Attach this to the image generator.**
  - The yellow bars inside the banners mark where lettering goes. They are not the real wording.
- **`ref_<belt>_spec.png`**: the same layout with labelled zones and the hex colour palette. It's for you to read; don't attach it.
- **`ingame_current_world.png` / `_ic.png` / `_tag.png`**: what the game draws today, for comparison.
- **`make_reference_images.py`**: regenerates every image above. Run it with `.venv/Scripts/python.exe docs/asset_dropin_prompts/batch_06_championship_belts/make_reference_images.py`.

## Workflow (about a minute per belt)

1. Open Gemini or Google AI Studio (Imagen), or any image model that accepts a reference image.
2. Attach the belt's `ref_<belt>_blockout.png`.
3. Paste the **Master Style Block**, then the belt's **Belt Prompt** below it.
4. Save the result as the file name in the table, in `D:\FrontPageSportsProWrestling\assets\belts\` (create the folder).
5. Check it against the **QA Checklist** at the bottom. Regenerate if any item fails.

Two output variants:

- **A. Realistic hero render.** This is the main ask. Use it for menus, title-change screens and the results screen.
- **B. 32-bit pixel icon.** This is optional. It's a small version matching the game's sprite style, for HUD and card rows. Add the **Pixel Icon Add-on** to the prompt and save it as `belt_<name>_icon.png`.

---

## Master Style Block (paste first, every time)

```text
Using the attached image ONLY as a layout and colour-placement guide (it is a flat blockout, not the final look), create a photorealistic product photograph of a professional wrestling championship title belt, laid perfectly flat and photographed straight-on from directly in front (orthographic front view, no perspective tilt, no rotation), centred on the canvas.

OUTPUT RULES:
- Canvas 1536 x 640 pixels, landscape. The whole belt fits inside the frame with roughly 40 px of margin on every side; nothing is cropped.
- Background: a perfectly flat, solid, uniform pure magenta #FF00FF. No gradient, no floor, no table, no cast shadow on the background, no reflections, no vignette.
- The belt is fully extended and symmetrical left-to-right: centre plate in the middle, two side plates on each side, leather strap tapering to snap tabs at both ends, exactly as placed in the reference.
- Materials: heavy cast and engraved metal plates with real depth (raised relief 3-6 mm, bevelled edges, deep engraving, polished high points and darker recessed areas); hard-fired coloured enamel inlays with a slight glassy sheen; thick genuine black cowhide leather strap with a subtle pebbled grain, rolled edges and tight contrasting perimeter stitching; small chrome snap studs.
- Lighting: soft studio key light from upper-front-left plus a broad fill, giving crisp specular highlights on the metal, but NO blown-out white areas and NO lens flare. Colours stay rich and saturated.
- Sharp focus edge to edge, high detail, 8k product-photography realism.
- NO people, NO hands, NO mannequin, NO watermark, NO extra text outside the belt, NO border, NO drop shadow outside the belt silhouette, NO magenta tint spilling onto the belt (no magenta in the metal reflections).
```

---

## Belt Prompts

### 1. WWF Heavyweight Championship (Winged Eagle): `belt_wwf_heavyweight.png`

```text
BELT: the classic late-1980s / 1990s WWF World Heavyweight Championship, the "Winged Eagle" belt.
- CENTRE PLATE: a large gold plate about 40% of the belt's width. A majestic eagle with fully spread, deeply feathered wings crowns the top of the plate, the wingtips sweeping up and outward past the plate edges, the eagle's head at top centre. Under the eagle sits a raised royal-blue enamel globe with gold continents and latitude/longitude lines. Above the globe a blue enamel banner reads "WWF"; below the globe a red enamel ribbon banner curves across the plate reading "WORLD HEAVYWEIGHT WRESTLING CHAMPION". The lower plate narrows to a shield point with engraved laurel scrollwork and small red jewel accents.
- SIDE PLATES (2 each side): rectangular gold plates with rounded corners, each with a raised circular red enamel medallion with a small engraved gold eagle in it.
- STRAP: black leather, white stitching, widest behind the centre plate.
- Overall: bright yellow-gold, royal blue and red; regal and heavy.
```

### 2. WWF Intercontinental Championship (classic oval): `belt_wwf_intercontinental.png`

```text
BELT: the classic late-1980s / early-1990s WWF Intercontinental Heavyweight Championship.
- CENTRE PLATE: a wide horizontal oval gold plate about 38% of the belt's width with a thick raised gold rim. Inside the rim a royal-blue enamel ring band; inside that a gold inner oval showing two side-by-side raised globe hemispheres (blue enamel oceans, gold continents). A red enamel banner across the top of the oval reads "WWF"; a red enamel banner across the bottom reads "INTERCONTINENTAL HEAVYWEIGHT CHAMPION". Fine engraved scrollwork fills the remaining gold.
- SIDE PLATES (2 each side): oval gold plates, each with a raised blue enamel oval centre.
- STRAP: black leather, white stitching.
- Overall: gold with strong royal blue, red secondary; polished and clean.
```

### 3. WWF Tag Team Championship (classic crest): `belt_wwf_tag_team.png`

```text
BELT: the classic mid-1980s / 1990s WWF World Tag Team Championship.
- CENTRE PLATE: a tall gold heraldic crest/shield about 36% of the belt's width with a double-peaked top edge. In the middle, a rounded royal-blue enamel panel holds a dark-blue globe, and in front of the globe two sculpted gold wrestler figures face each other in a collar-and-elbow lock-up. A small red enamel banner along the top of the crest reads "WWF"; a wide red enamel ribbon banner across the bottom reads "WORLD TAG TEAM CHAMPIONS". Engraved gold scrollwork around the panel.
- SIDE PLATES (2 each side): rectangular gold plates with rounded corners, each with a raised circular blue enamel medallion.
- STRAP: black leather, white stitching.
- Overall: gold, royal blue and red, with the two wrestler figures in crisp raised relief.
```

### 4. WCW World Heavyweight Championship ("Big Gold Belt"): `belt_wcw_heavyweight.png`

```text
BELT: the WCW World Heavyweight Championship, the famous "Big Gold Belt".
- CENTRE PLATE: a very large, wide oval solid-gold plate, the biggest of the batch, about 42% of the belt's width. Its whole surface is covered in ornate, deeply engraved filigree and scrollwork in concentric rings, with a beaded/pebbled border running around the rim. At the centre is a raised, all-gold engraved globe inside a smaller raised oval. At the top centre a small gold crown sits above a rectangular nameplate with a red enamel field reading "WCW". Across the lower part of the oval, a red enamel ribbon reads "WORLD HEAVYWEIGHT WRESTLING CHAMPION". Almost no other colour: this belt is about lavish, heavy, antique-polished gold.
- SIDE PLATES (2 each side): rectangular gold plates with rounded corners, heavily engraved, each with a small raised red enamel medallion.
- STRAP: black leather, gold stitching.
- Overall: overwhelmingly deep yellow gold, a little red, elegant and old-world.
```

### 5. nWo World Heavyweight Championship (spray-painted Big Gold): `belt_nwo_heavyweight.png`

```text
BELT: the nWo version of the WCW World Heavyweight "Big Gold Belt": the same large wide oval engraved gold centre plate, crown, nameplate, raised globe and filigree as a classic Big Gold belt, but defaced by the nWo.
- DEFACEMENT: rough hand-sprayed matte black spray paint has been slashed across the centre plate in broad diagonal strokes, partly covering the engraving, with overspray speckle and a few drips. Over the black, the letters "nWo" are spray-painted big in crude white with a lowercase n, an uppercase W and a lowercase o, slightly tilted, with paint drips running down from the letters. The red enamel areas are painted over black. Gold still shows through around the edges and between strokes, scuffed and scratched.
- SIDE PLATES (2 each side): gold, each centre medallion sprayed black, with small white spray tags.
- STRAP: black leather, a white spray streak across each end of the strap.
- Overall: a black-and-white "outlaw" look over battered gold; gritty, vandalised and rebellious, but still clearly a real metal belt (sharp focus, real paint texture).
```

> **If the generator refuses brand names:** drop the lettering words ("WWF", "WCW", "nWo", "WORLD HEAVYWEIGHT …") and write `engraved block lettering` in their place. The shapes, colours and layout carry most of the recognisability, and you can add text afterwards in an image editor.

---

## Pixel Icon Add-on (optional variant B)

Add this after the belt prompt to get a small in-game sprite instead of a photo:

```text
OVERRIDE STYLE: instead of a photograph, render this exact belt as crisp 32-bit PS1/Saturn / Capcom CPS-2 arcade pixel art. Canvas 512 x 192, solid flat #FF00FF background, belt filling the width with ~16 px margin. Dark 1-px outlines, 4-6 shade ramp for the gold, clean enamel colour blocks, hard pixel edges, NO anti-aliased magenta halo, NO dithering noise, NO blur, NO text smaller than 8 px tall (simplify lettering to blocky marks if needed).
```

Save as `assets\belts\belt_<name>_icon.png`. The game can scale it down to its 64-140 px belt slots without losing readability.

---

## QA Checklist (reject and regenerate if any fail)

- [ ] Background is pure flat `#FF00FF` with no gradient or shadow, and no magenta glow on the belt's edges.
- [ ] Straight-on front view with the belt horizontal and left/right symmetrical; nothing cut off.
- [ ] Centre plate plus **two side plates per side**, in the same places as in the blockout.
- [ ] The colours match the spec sheet: gold, enamel colours and black leather.
- [ ] The metal shows real depth (relief, bevels, engraving) rather than flat yellow.
- [ ] Any lettering is spelled correctly. If it isn't, regenerate, or remove the text and add it in an editor.
- [ ] No hands, people, props or watermark.
- [ ] nWo only: the white "nWo" spray is legible and gold still shows around the black paint.
