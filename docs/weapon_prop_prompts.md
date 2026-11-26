# Front Page Sports Pro Wrestling — Realistic Weapon & Prop Prompt Guide

This document collects ready-to-use image-generation prompts and **7 generated sample previews** for upgrading the procedural ringside and held weapons in `src/ring.py` (`draw_announce_table_32`) and `src/main.py` (`Wrestler.draw_32`) (**folding steel chairs**, **bamboo kendo stick**, and **brass ring bell & mallet**).

---

## Visual Direction & Technical Spec

| Property | Target Specification |
| :--- | :--- |
| **Style Anchor** | Weathered semi-photorealistic 3D-rendered arena props matching the baked-in diamond-plate steel steps in `assets/ring_classic_wwf.png` |
| **Camera Angle** | ~25° elevated front three-quarter hard-cam broadcast angle (ringside props); clean side-3/4 angle pointing right (held sprites, flipped horizontally for left) |
| **Lighting** | Crisp overhead arena spotlights with strong specular edge highlights and crevice ambient occlusion so silhouettes hold up on the `640×360` framebuffer (`fb32`) |
| **Background** | Solid flat pure magenta (`#FF00FF`) with **zero cast floor shadow** or floor reflection (shadows are drawn in-engine) |
| **Target `fb32` Sizes** | Chair: ~`24×34 px` ringside / `18×24 px` held · Kendo Stick: ~`34×10 px` · Ring Bell + Mallet: ~`24×14 px` |

> **Why `#FF00FF` Magenta Instead of Chroma-Green?**
> `src/sprite_loader.py` keys out green globally, which would eat the **Classic WWF dark forest green** and **teal** folding chairs. Using flat pure magenta (`#FF00FF`) (or native transparent PNG) avoids collisions across all 7 arena chair palettes, bamboo wood tones, and brass gold.

---

## 1. Folding Steel Wrestling Chairs

### Generated Sample Previews

- **Ringside Brushed Chrome Chair:**
  ![Ringside Folded Brushed Chrome Steel Chair](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_chair_ringside_chrome_1795715434431.jpg)
- **Ringside Classic WWF Forest Green Chair:**
  ![Ringside Folded Classic WWF Forest Green Steel Chair](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_chair_ringside_green_1795715419980.jpg)
- **Held Brushed Silver-Steel Chair:**
  ![Held Brushed Silver-Steel Folding Chair](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_chair_held_1795715398560.jpg)

### Prompt 1A — Ringside Folded Steel Chair (Broadcast Angle)

Swap `[COLOR/FINISH]` using the arena theme presets table below—or use the **brushed chrome** base and tint it dynamically in code for all 7 arena themes defined in `src/ring.py`.

```text
Game prop asset of a classic 1990s pro-wrestling tubular steel folding chair, folded completely flat and standing upright, viewed from a slightly elevated front three-quarter broadcast camera angle (about 25 degrees looking down). Authentic Samsonite-style metal arena folding chair with [COLOR/FINISH], curved stamped-steel backrest panel with horizontal embossed ribs, clean open rectangular gap between the backrest and contoured metal seat pan, visible steel rivets, side folding hinge brackets, slender tubular steel legs folded tightly together, and worn black rubber foot caps. Realistic weathered metallic surface with subtle arena scuffs, fine scratches, edge wear, minor dents, and crisp overhead arena spotlight specular highlights. Semi-photorealistic 3D-rendered game asset style matching weathered steel ring steps, sharp silhouette readability for downscaling, no cartoon outlines, no text or logos. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero cast floor shadow, no ground reflection, no other objects.
```

#### Arena Theme `[COLOR/FINISH]` Presets (`chair_style` in `src/ring.py`)

| `chair_style` | Arena Example | `[COLOR/FINISH]` Replacement Text |
| :--- | :--- | :--- |
| `chrome` | ECW Arena / Neutral Base | `brushed bare chrome and galvanized silver steel with dark gunmetal scuffs and subtle dents` |
| `green` | Classic WWF | `dark forest green powder-coated enamel steel with chipped paint revealing bare silver metal along the edges and hinges` |
| `black_gold` | WCW Nitro | `matte charcoal-black painted steel with metallic gold trim accents and scuffed metallic edges` |
| `royal_gold` | Royal Rumble / PPV | `deep royal blue painted steel with subtle gold trim accents and worn silver scratches` |
| `crimson` | Raw / Attitude | `deep crimson-red painted steel with scuffed edges and silver rivets` |
| `teal` | SummerSlam / Starrcade | `dark teal painted steel with worn metallic edge highlights` |
| `orange_black` | Halloween Havoc | `burnt orange and matte black painted steel with distressed arena scratches` |

---

### Prompt 1B — Held / Swinging Steel Chair (Wrestler Weapon Sprite)

```text
Game weapon sprite of a classic pro-wrestling metal folding steel chair folded completely flat, viewed from a clean side-three-quarter angle tilted slightly upright as if held in a wrestler's hands ready to swing to the right. Brushed silver-steel tubular frame, curved stamped-steel backrest with embossed ribs, open gap above the contoured seat pan, metal rivets, side hinge brackets, and black rubber foot tips. Realistic scuffed metallic finish with bright overhead arena spotlight reflections and strong value contrast so the shape reads clearly at small pixel resolution. Semi-photorealistic 3D-rendered game prop, no hands, no wrestler, no motion blur, no text. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero cast shadow, no floor.
```

---

## 2. Bamboo Kendo Stick (Singapore Cane)

### Prompt 2A — Ringside Bamboo Kendo Stick (Diagonal)

![Ringside Bamboo Kendo Stick Sample](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_kendo_ringside_1795715403098.jpg)

```text
Game prop asset of an authentic pro-wrestling bamboo kendo stick (Japanese shinai / Singapore cane), lying diagonally from bottom-left to top-right, viewed from a slightly elevated front three-quarter broadcast camera angle (25 degrees looking down). Constructed of four tightly bound natural golden-tan split bamboo slats with visible bamboo nodes, subtle wood grain, slight battle scuffs and light splinter wear near the striking end, capped at the top tip with a white-tan leather sakigawa cap, a thin leather nakayui tie band wrapped around the upper third with taut cord running down the side, and a dark charcoal-black wrapped athletic grip tape and leather tsuka handle at the bottom left. Overhead arena spotlighting creating a crisp warm specular highlight along the top ridge of the bamboo and deep crevice shading between the slats. Semi-photorealistic 3D-rendered game asset, sharp clean edges, not a wooden sword or bo staff, no text. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero floor shadow, no background clutter.
```

### Prompt 2B — Held / Swing-Ready Bamboo Kendo Stick (Facing Right)

![Held Bamboo Kendo Stick Sample](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_kendo_held_1795715400671.jpg)

```text
Game weapon sprite of an authentic pro-wrestling bamboo kendo stick (shinai), angled diagonally upward pointing to the upper-right at a 35-degree ready-to-swing angle, grip at bottom-left and striking tip at top-right. Four bound golden-tan split bamboo staves with natural bamboo joints and scuffed grain, tan leather tip cap, middle leather tie band with cord, and dark black taped leather handle grip at the base. Crisp overhead arena spotlight highlight along the bamboo shaft for strong small-scale visibility. Semi-photorealistic 3D-rendered game prop, no hands, no motion blur, no text. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero cast shadow, no floor.
```

---

## 3. Wrestling Ring Bell & Mallet (Bell Hammer)

### Prompt 3A — Ringside Brass Ring Bell + Mallet (Timekeeper Set)

![Ringside Brass Ring Bell and Mallet Sample](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_bell_ringside_1795715405824.jpg)

```text
Game prop asset of a classic heavy pro-wrestling brass ring bell mounted on a dark wooden base, with its brass-headed wooden mallet resting right beside it to the right, viewed from a slightly elevated front three-quarter broadcast camera angle (25 degrees looking down). The bell is a wide, heavy spun-brass boxing/wrestling ring dome bell (NOT a small hotel desk bell) with a central steel mounting nut on top, warm polished-yet-aged brass sheen, subtle strike dents and patina around the lower rim, bolted onto a thick dark walnut square hardwood plinth. Next to it sits a classic ring bell mallet with a turned dark hardwood handle and a heavy cylindrical solid brass striking head with worn metallic edges. Dramatic overhead arena spotlighting creating bright golden specular glints on the brass dome and hammer head, with rich dark ambient occlusion under the bell rim. Semi-photorealistic 3D-rendered game prop matching weathered arena equipment, sharp readable silhouette, no text or logos. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero cast floor shadow, no table.
```

> **Tip:** Want the brass bell to stay on the ringside table after a wrestler picks up the mallet? Remove `"with its brass-headed wooden mallet resting right beside it to the right"` and `"Next to it sits a classic ring bell mallet..."` from Prompt 3A, and composite **3B** next to it while `bell_hammer_available` is `True`.

### Prompt 3B — Held Ring Bell Mallet / Hammer (Weapon Sprite)

![Held Brass Ring Bell Mallet Sample](C:/Users/droma/.gemini/antigravity-cli/brain/dbc9ff2c-d32f-4b15-854e-651a9ffefb4f/sample_bell_hammer_held_1795715404332.jpg)

```text
Game weapon sprite of a heavy pro-wrestling ring bell mallet (bell hammer), angled diagonally pointing up and to the right (handle at bottom-left, heavy brass hammer head at top-right) ready to swing. Turned dark walnut hardwood handle with realistic wood grain and slightly worn grip, topped with a chunky cylindrical solid brass striking head featuring chamfered edges, subtle impact scratches, and bright golden overhead arena spotlight highlights. Semi-photorealistic 3D-rendered game prop, bold silhouette readable at small arcade sprite size, no hands, no motion blur, no text. Completely isolated in the center on a solid flat pure magenta (#FF00FF) background, zero cast shadow, no floor.
```

---

## 4. Style Tuning & Engine Integration Notes

1. **Blending Closer to Fire Pro Wrestler Sprites** (`assets/referee_firepro.png`):
   - Replace `Semi-photorealistic 3D-rendered game asset, no cartoon outlines` with:
     `Detailed realistic-proportioned 32-bit arcade hand-painted sprite with crisp subtle dark ink outer contour, realistic metallic/wood texture shading, and high-contrast specular highlights`
   - Alternatively, keep the realistic 3D renders above and pass **held** weapon sprites through `_quantize_32bit_arcade` in `src/sprite_32bit.py` (which adds the 1px `(16, 14, 22)` dark outline), while keeping **ringside floor** props smoothscaled without quantization so they match your arena plates.
2. **Magenta Chroma-Keying & Fringe Cleanup:**
   - Because image generators often output `.jpg` files with slight magenta compression haloing along edges, add a magenta key helper alongside `_key_out_chroma_green_global` in `src/sprite_loader.py` (keying pixels where `r` and `b` are both high and `g` is low, followed by a 2-pass magenta de-spill on border pixels where `min(r, b) > g`).
3. **Code Touchpoints for Wiring Assets In:**
   - **Ringside floor props:** `src/ring.py` (`WrestlingRing.draw_announce_table_32`)
   - **Held weapons:** `src/main.py` (`Wrestler.draw_32`)
   - **Hitbox note:** `src/collision_shapes.py` lines 289–290 currently check `actor.has_chair` for extended weapon reach—worth expanding to `actor.weapon_kind in ("chair", "kendo_stick", "bell_hammer")` when wiring in the new weapon art.
