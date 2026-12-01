# 3D-like wrestlers: Gemini turnarounds → image-to-3D → game sprites

Goal: proper 3D models of **Hulk Hogan** and **The Ultimate Warrior**, guided by the existing 2D art
(`assets/hulk_hogan_angles16.png`, `assets/ultimate_warrior_angles16.png`). The game then
pre-renders them into 8-direction sprites posed by the game's own animation.

## Step 1: turnaround images (Gemini)

Image-to-3D tools need clean, neutral reference views. The pose is an **A-pose** (arms ~45° down
from the shoulders, legs slightly apart), which rigs cleanly.

Attach the 2D reference sheet to the chat. Generate each view as its own image (square, ≥1024 px),
then one combined sheet.

### Shared rules (paste at the end of every prompt)

> Full body, head to toe fully visible with a small margin, centred. Neutral A-pose: standing
> straight, feet shoulder-width apart, arms held about 45 degrees away from the body, hands
> relaxed and open, palms facing the thighs, neutral facial expression, mouth closed.
> Orthographic-looking straight-on camera at chest height, no perspective distortion, no
> foreshortening. Plain flat light-grey background (#D0D0D0), no floor, no shadows, no props,
> no text, no logos. Soft even studio lighting from the front, no strong highlights or rim
> lights. Realistic proportions, semi-realistic 3D game character style with clean forms and
> clear material separation (skin, fabric, leather). Consistent character and outfit across views.

### Hulk Hogan, 1980s (front view)

Reference art: `assets/hulk_hogan_angles16.png` (attach it).

> Hulk Hogan as a 1980s professional wrestling champion, front view, facing the camera.
> 6'7" (2.01 m) tall, very muscular bodybuilder build with huge arms, broad shoulders, thick
> chest and a slight midsection. Deep tan skin. Blonde horseshoe mustache running down past the
> corners of the mouth to the jawline. Bald on top with long straight blonde hair hanging from
> the sides and back of the head to the shoulders, covered by a red bandana tied at the back.
> Bright yellow wrestling trunks (brief cut) with a red waistband. Red knee pads. Tall yellow
> leather wrestling boots with laces up the front, ending mid-shin. Red wristbands on both
> wrists. [shared rules]

Then: *"Same character, exact same outfit and proportions: right side view (profile facing
left)."*, then *"…back view."*, then *"…three-quarter front view, turned 45 degrees to his
left."* Finish with *"Combine the front, side and back views side by side on one sheet,
same scale, feet aligned on one line."*

### The Ultimate Warrior, early 1990s (front view)

Reference art: `assets/ultimate_warrior_angles16.png` (attach it).

> The Ultimate Warrior as an early-1990s professional wrestler, front view, facing the camera.
> 6'2" (1.88 m) tall, extremely muscular bodybuilder physique with a huge V-taper, massive
> shoulders, arms and lats, defined abs, tanned skin. Long, thick, wavy brown hair down past the
> shoulders, big and wild on top. Face paint: bright yellow-orange base over the whole face,
> a hot-pink/red band across the eyes, and red streaks running from the forehead down across
> the face. Small neon yellow-green wrestling trunks with a bold magenta tribal design on the
> front and back (no letters). Striped armbands (orange, yellow, pink) around both upper arms
> with long coloured tassels hanging from them. Striped yellow and pink wristbands. Magenta knee
> pads with orange centres. Magenta wraps below the knees with long fringe tassels (neon
> yellow-green and pink) hanging down over the boots. Short pink and yellow wrestling boots.
> [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### Mr. Perfect (Curt Hennig), early 1990s (front view)

Reference art: `assets/mr_perfect_angles16.png` (attach it).

> Mr. Perfect (Curt Hennig) as an early-1990s professional wrestler, front view, facing the
> camera. 6'3" (1.91 m) tall, muscular athletic build: broad shoulders, big arms, thick chest,
> defined but not bodybuilder-huge. Tanned skin, clean-shaven, square jaw, confident smirk
> (keep it subtle and neutral for the turnaround). Curly golden-blonde mullet: short curls on
> top, long tight curls down to the shoulders at the back. One-piece wrestling singlet with
> wide shoulder straps, split down the middle: one half neon lime green, the other half black,
> with jagged black lightning-bolt shapes cutting into the green side and green bolts into the
> black side, cut high on the thigh. Black knee pads. Black leather wrestling boots to mid-shin
> with yellow laces and a thin yellow band around the top. White wristbands on both wrists.
> [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### Owen Hart, mid-1990s (front view)

Reference art: `assets/owen_hart_angles16.png` (attach it).

> Owen Hart as a mid-1990s professional wrestler, front view, facing the camera. 5'10"
> (1.78 m) tall, compact and muscular: strong shoulders and arms, lean waist, powerful legs.
> Fair skin, clean-shaven, boyish face. Straight blonde hair, shoulder length, parted and
> falling around the face. One-piece black wrestling singlet with thin magenta trim along the
> straps and leg openings, and magenta side panels on the hips and thighs with white jagged
> flame shapes, cut high on the thigh. Black knee pads with magenta bands just above and
> below them. Black leather wrestling boots to mid-shin with white laces and a white band
> around the top. White wristbands on both wrists. No logos or text. [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### Bret Hart, mid-1990s (front view)

Reference art: `assets/bret_hart_angles16.png` (attach it).

> Bret "The Hitman" Hart as a mid-1990s professional wrestler, front view, facing the camera.
> 6'0" (1.83 m) tall, solid athletic build: strong shoulders and chest, thick arms and thighs,
> not a bodybuilder. Fair-to-light-tan skin, clean-shaven, square jaw, serious expression. Long
> straight black hair past the shoulders, parted in the middle, slightly wavy at the ends.
> Hot-pink singlet top with wide shoulder straps (a small silver-and-black emblem on the chest,
> no letters) tucked into full-length black wrestling tights that run down into the boots, with
> two thin hot-pink stripes down the outside of each leg. Black elbow pads on both arms.
> Black knee pads. Tall black leather wrestling boots to mid-shin with hot-pink laces and a
> thin hot-pink band around the top. White athletic tape on both wrists. [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### Shawn Michaels, mid-1990s (front view)

Reference art: `assets/shawn_michaels_angles16.png` (attach it).

> Shawn Michaels ("The Heartbreak Kid") as a mid-1990s professional wrestler, front view, facing
> the camera. 6'1" (1.85 m) tall, lean and toned: athletic shoulders, defined abs, slim waist,
> not bulky. Tanned skin, clean-shaven, confident expression kept neutral. Long straight
> dirty-blonde hair past the shoulders, swept back from the face. Bare chest. Full-length
> deep-red wrestling tights tucked into the boots, with a white-and-black zebra-stripe panel
> down the outside of each leg and small gold broken-heart shapes on the front of the hips and
> thighs (no letters). Built-in red knee pads. Tall white leather wrestling boots to mid-shin
> with red laces and red toes and soles. White wristbands on both wrists. [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### "Macho Man" Randy Savage, late 1980s (front view)

Reference art: `assets/macho_man_angles16.png` (attach it).

> "Macho Man" Randy Savage as a late-1980s professional wrestler, front view, facing the camera.
> 6'2" (1.88 m) tall, very muscular and thick: big chest and shoulders, powerful arms, strong
> legs. Deep tan skin. Full dark-brown beard, trimmed short and neat. Long dark-brown wavy hair
> to the shoulders, under a bandana tied at the back with the knot and tails hanging down: the
> bandana is tie-dyed magenta and bright yellow. No sunglasses (they get in the way of the 3D
> face; add them later if wanted). Bright yellow wrestling trunks (brief cut) with magenta stars
> on the front and back. Magenta knee pads. Tall bright-yellow leather wrestling boots to
> mid-shin with yellow laces. White athletic tape on both wrists. [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

### "Million Dollar Man" Ted DiBiase, late 1980s (front view)

Reference art: `assets/million_dollar_man_angles16.png` (attach it).

> "Million Dollar Man" Ted DiBiase as a late-1980s professional wrestler, front view, facing
> the camera. 6'3" (1.91 m) tall, muscular and solid: broad shoulders, thick chest and arms,
> not bodybuilder-lean. Tanned skin. Short, neatly trimmed dark-brown full beard. Dark-brown
> hair, collar length, full and swept back. Black wrestling trunks (brief cut) with a gold
> waistband and gold dollar-sign symbols on the front and back. Black knee pads. Tall black
> leather wrestling boots to mid-shin with gold laces and a gold band around the top. White
> athletic tape on both wrists. [shared rules]

Same follow-ups (side, back, 3/4, combined sheet).

Note: Mr. Perfect, Owen Hart and Ted DiBiase are in the stored roster, not the active ten
(`assets/roster_active.json`). Their models can be imported and rendered now; they appear in
matches once they're moved into the active roster.

### Checklist before moving on
- Same outfit, colours and proportions in every view (regenerate any that drift).
- Both hands visible and separate from the body.
- Feet flat, nothing cropped.
- Save as `refs/hogan_front.png`, `refs/hogan_side.png`, `refs/hogan_back.png` (same for `perfect_…`, `owen_…`, `bret_…`, `hbk_…`, `macho_…`, `dibiase_…` and
  `warrior_…`). Any folder is fine; tell me where.

## Step 2: image-to-3D

Any of these works; all export **GLB** with textures:

| Tool | Notes |
|---|---|
| **Meshy** (meshy.ai) | "Image to 3D" → upload front (or multi-view: front/side/back). Choose *A-pose*, *PBR textures*, target ~30–50k polys, **export GLB**. |
| **Tripo** (tripo3d.ai) | "Multi-view to 3D" with front/side/back, *quad topology* if offered, export GLB. |
| **Hunyuan3D-2** (open source) | Runs locally with a strong GPU, or on its Hugging Face space. Shape + texture, export GLB. |

Tips:
- Use the multi-view input when the tool offers it: far better backs and sides.
- If hands or boots come out mushy, regenerate. Those matter most for the sprites.
- Don't rig it in the tool: the import step fits our game skeleton.

Save the results as `hogan.glb` and `warrior.glb` and tell me the path.

## Step 3: into the game (automatic)

```
blender -b --python tools/blender3d/import_character.py -- path/to/hogan.glb hogan
blender -b --python tools/blender3d/render_sprites.py -- build/sprites/hogan_poses.json --character build/characters/hogan.blend
```

`import_character.py`:
1. Cleans up the model: feet on the floor, facing +Y, scaled to the legend's real height.
2. Fits the game's 52-bone skeleton to the model's proportions.
3. Skins it with automatic weights.
4. Saves `build/characters/<legend>.blend`.

`render_sprites.py` then renders every game pose in 8 directions from the broadcast camera
angle, and the game draws those sprites in the 3D ring.
