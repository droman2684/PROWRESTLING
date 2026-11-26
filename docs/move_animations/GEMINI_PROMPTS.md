# Gemini Collaboration Prompts — Wrestling Move Animation Packs (01–08)

Ready-to-paste prompts to share with **Gemini** alongside `docs/move_animations/README.md` and any move pack (`01` through `08`), starting with **Pack 1** (`01_common_bread_and_butter_basics.md`).

---

## Prompt 1 — Sprite-Sheet Art Generation (Attach Pack 1 `.md` + Wrestler's Base `*_firepro.png` Sheet)

Use this when you want Gemini to **generate the actual 32-bit arcade animation sprite sheets** for Pack 1 (or any later pack):

```text
I am building 32-bit arcade wrestling move animations for my game, "Front Page Sports: Pro Wrestling" (640x360 retro PS1/Saturn/CPS-2 pixel art aesthetic, inspired by Fire Pro Wrestling & WWF Royal Rumble).

Attached are:
1. `01_common_bread_and_butter_basics.md` (Pack 1: Knife-Edge Chest Chop, Running Clothesline/Lariat, Snapmare, Arm Drag, and Hip Toss)
2. The reference base sprite sheet for the wrestler: [INSERT WRESTLER NAME, e.g. BRET HART — `bret_hart_firepro.png`]

Please generate a clean, game-ready additive animation sprite sheet for the SAME SINGLE WRESTLER matching the exact likeness, ring gear, colors, proportions, lighting, and bold 1-2px dark ink outlines of the attached reference sheet.

STRICT TECHNICAL RULES:
- Background: 100% solid flat uniform chroma-magenta (#FF00FF). NO gradients, NO grid lines, NO borders, NO boxes, NO text labels, NO frame numbers, NO floor/drop shadows, NO second wrestler in any cell.
- Orientation & Scale: All poses facing RIGHT, identical character standing height (~92px equivalent scale) and head/body proportions across every frame so frames never shrink or bounce.
- Art Style: Razor-sharp 32-bit arcade pixel art (CPS-2 / Fire Pro style), crisp cel-shading, zero motion blur, zero anti-aliased pink/magenta edge halos.
- Layout: Generate ONE move at a time (or a clean 4-row x 5-column non-overlapping grid if generating the whole Pack 1 attacker set), keeping generous magenta padding between every sprite so nothing overlaps.

Let's start with Pack 1, Move #1 (Knife-Edge Chest Chop) and Move #2 (Running Clothesline / Lariat) using the exact attacker & defender keyframes listed in `01_common_bread_and_butter_basics.md`. First confirm the exact grid cell map (Row x Col -> pose_key), then generate the sprite sheet image.
```

---

## Prompt 2 — Full 60 Hz Engine Spec, Tick Tables & Implementation Design (Attach `README.md` + Pack 1 `.md`)

Use this when you want Gemini to **design the synchronized 60 Hz timelines, sprite-sheet grid layouts, hitbox/limb-wear hooks, and integration plan** before coding or generating art:

```text
You are a senior combat animator and retro arcade gameplay engineer helping me expand "Front Page Sports: Pro Wrestling" (Python + pygame-ce, fixed 60 Hz simulation, 640x360 32-bit framebuffer upscaled 2x to 1280x720, 25 playable wrestling legends).

I have attached:
- `README.md` (global animation & additive cache standards)
- `01_common_bread_and_butter_basics.md` (Pack 1 — the 5 most common every-match wrestling moves: Knife-Edge Chest Chop, Running Clothesline/Lariat, Snapmare, Arm Drag, and Hip Toss v2 Upgrade)

Using our existing synchronized 60 Hz paired-move architecture (`grapple_moves_v2.py` tick tables + additive sidecar sprite sheets), please produce a complete production package for Pack 1 covering all 5 moves:

1. **Additive Sprite Sheet Layout (`assets/<id>_pack01_basics_v2.png`):**
   - Exact unified Row x Column cell map listing every unique attacker pose and defender sell pose across all 5 moves (reusing existing poses like `idle`, `run`, `grapple_lock`, `vic_mat_bounce`, and `down` wherever clean so total cell count stays tight and practical).
   - Ready-to-paste image generation prompt for each row/sheet on a flat `#FF00FF` magenta background with zero grid lines, zero text, and zero ground shadows.

2. **60 Hz Synchronized Tick Timelines (for all 5 moves):**
   - Tick-by-tick table with: `Ticks`, `Attacker Pose`, `Defender Pose`, `Atk (F, U, L)`, `Def (F, U, L)`, `Atk Front`, `Grip Anchor`, `Trail`, and exact `Primary Impact Tick` + `Audio Cue Schedule`.
   - Zero landing snaps (`0px` exit jump), exact height-scaled grip alignment, and clear anticipation -> active -> impact -> recovery rhythm.

3. **Gameplay & Personality Wiring:**
   - Exact damage, stamina cost, momentum gain, 3-zone limb-wear deltas (`head` / `torso` / `legs`), weight-class gating (`cruiser` / `heavy` / `super_heavy`), and alignment / signature legend triggers (e.g., Ric Flair corner chop `"WOOO!!"`, heavyweight lariat flip-bump).

HARD CONSTRAINTS (DO NOT VIOLATE):
- Keep `CACHE_VERSION == 26` untouched — all new sheets MUST use isolated additive sidecar disk caches (like `fg_v2` / `mg_v2` / `hg_v2` / `cg_v2`).
- Never modify any existing shipped baseline PNGs in `assets/`.
- Keep `len(ROSTER) == 25` and `len(ROSTER_BY_ID) == 25` unchanged.

Let's complete Pack 1 thoroughly first; once approved, I will share Pack 2 (`02_common_running_and_rebounds.md`).
```

---

## Prompt 3 — Quick Follow-Up When Moving to Packs 2–8

Once Pack 1 is finished in the same Gemini conversation, attach the next `.md` file and paste:

```text
Great — Pack [N-1] looks solid. Now I'm attaching Pack [N] (`[FILENAME].md`).
Please produce the exact same deliverables for these 5 moves using the identical 60 Hz tick-table format, additive `#FF00FF` sprite-sheet cell map, limb-wear/weight-class hooks, and `CACHE_VERSION == 26` additive sidecar rules.
```
