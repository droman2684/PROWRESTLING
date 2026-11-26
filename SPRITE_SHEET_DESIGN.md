# 32-Bit Wrestling Concept — Animation Sprite Sheet Design

**Visual Direction:** Blends the pre-rendered 3D sphere-body sports sprite aesthetic of `E:\FrontPageSportsFootballPro` (smooth volumetric shading, crisp dark outlines, overhead specular highlights, grounded drop shadows, recolourable material layers) with the classic arcade framing, bold silhouettes, and high-impact animation beats of **WWF WrestleFest** (1991) and **WWF Royal Rumble** (Genesis, 1993).

**Scope:** Strictly the **wrestling ring** and **two wrestlers** — no crowd, arena, referee, HUD, or secondary props.

---

## 1. Camera, Scale & Rendering Spec (32-Bit Upgrade)

| Parameter | Specification | Notes |
|---|---|---|
| **Camera Projection** | Orthographic / high 3/4 arcade angle (**30°–35° elevation**) | Matches `FrontPageSportsFootballPro` (`35°`) while keeping WrestleFest's clear ring depth & horizontal movement lanes. |
| **Target Resolution** | `640 × 360` or `640 × 480` internal 32-bit framebuffer | True 16/24-bit color depth (no 16-color Genesis palette limits), crisp 1 px dark silhouette outline. |
| **Wrestler Standing Height** | **120 px** in-game (baked at **240 px** source, 0.5× downsample) | Matches `sprite_kit` RC #55 standard; gives chunky, readable 32-bit presence inside a ~440 px wide ring. |
| **Cell Size (Solo Poses)** | `160 × 160 px` (anchor foot point at `x=80, y=136`) | Extra headroom for overhead lifts, top-rope jumps, and wide clotheslines. |
| **Cell Size (Paired Moves)** | `240 × 180 px` (shared center anchor `x=120, y=144`) | Ensures clean alignment for lock-ups, scoop slams, suplexes, and pins. |
| **Facings** | **8 primary facings** (45° steps; left/right mirrored where symmetric) or **16 facings** for smooth 360° ring movement | Upgrade over WrestleFest/Royal Rumble's 4-way/8-way facing while staying snappy and responsive. |
| **Lighting** | Overhead arena key light (top-left, slight warm tint) + cool rim fill + soft elliptical ground shadow on canvas | Preserves the glossy, sculpted 90s pre-rendered look of `FrontPageSportsFootballPro`. |

---

## 2. Two-Wrestler Roster & Material Palette

Compatible with `FrontPageSportsFootballPro`'s recolourable shader/layer pipeline (`color = material_rgb × shade + spec`):

| Material Slot | Wrestler A (Babyface Powerhouse) | Wrestler B (Heel Brawler) |
|---|---|---|
| `singlet` / `trunks` | Royal Blue `(30, 72, 185)` | Crimson Red `(175, 28, 36)` |
| `trim` / `stripe` | Bright White `(242, 242, 245)` | Obsidian Black `(26, 26, 32)` |
| `accent` / `belt` | Championship Gold `(224, 182, 48)` | Brushed Silver `(186, 192, 200)` |
| `boots` / `pads` | Matte Black `(28, 28, 34)` | Crimson / Black `(40, 22, 26)` |
| `tape` (wrists) | Athletic White `(236, 236, 236)` | Dark Charcoal `(44, 44, 50)` |
| `skin` | Warm Tan `(204, 146, 102)` | Fair / Ruddy `(218, 168, 134)` |
| `hair` | Dark Brown `(46, 30, 20)` | Bleached Blond `(226, 198, 108)` |

> **Body Proportions:** Uses a heroically broadened version of `figure3d.py`'s sphere-chain skeleton (wider deltoids/traps, thicker chest and thighs, slightly heavier forearms) to evoke 1991–1993 arcade wrestling proportions without losing `FrontPageSportsFootballPro`'s unmistakable silhouette.

---

## 3. Wrestler Animation Sprite Sheet Layout

### Solo Sheet (per wrestler — 8 rows, up to 8 frames per row)

| Row | Animation | Frames | Loop | Gameplay Purpose (WrestleFest / Royal Rumble feel) |
|---|---|---|---|---|
| **0** | `idle_stance` | 4 | Loop | Rhythmic knees-bent combat bounce, fists raised, ready to strike or lock up. |
| **1** | `walk` | 8 | Loop | Grounded ring stalk with slight shoulder roll (matches `sprite_kit` 8-frame walk). |
| **2** | `run_dash` | 8 | Loop | Leaning forward sprint for Irish Whip rebounds and running attacks. |
| **3** | `strike_punch` | 4 | Once | Wind-up → jab/cross → heavy forearm/clubbing blow → recovery. |
| **4** | `strike_heavy` | 4 | Once | Running clothesline / big boot (anticipation, extended impact, follow-through, land). |
| **5** | `grapple_initiate` | 3 | Once | Hands reaching out → collar-and-elbow clinch stance → struggle lean. |
| **6** | `hit_stagger_fall` | 5 | Once | Flinch → stumble back → airborne knockdown → mat bounce → flat on back (`down`). |
| **7** | `getup_and_taunt` | 5 | Once | Roll to knee → push up to feet (3 frames) + 2-frame signature flex / crowd taunt. |

### Paired Two-Wrestler Sheet (Synchronized Lock-Up & Power Moves)

| Row | Sequence | Frames | Notes |
|---|---|---|---|
| **P0** | `collar_elbow_tieup` | 4 | Test-of-strength tug-of-war (neutral, A advantage, B advantage, break) — core Royal Rumble / WrestleFest mechanic. |
| **P1** | `scoop_body_slam` | 6 | Duck under → scoop lift → apex hold (1-frame hangtime) → slam arc → mat impact (screen shake) → stand over. |
| **P2** | `vertical_suplex` | 6 | Front facelock → lift to vertical hold → arch back → flat-back impact → roll away. |
| **P3** | `irish_whip_send` | 4 | Wrist grab → spin/pull → launch release → recoil stance (victim transitions to `run_dash`). |
| **P4** | `pin_cover` | 4 | Drop onto downed opponent → hook leg → hold for 3-count → kick-out push-off. |

---

## 4. Wrestling Ring Asset Breakdown (Layered 2.5D Depth)

To allow wrestlers to move naturally behind the front ropes, bounce off the side/back ropes, and cast shadows onto the mat, the ring is composed of **5 clean depth-sorted sprite layers**:

1. **Layer 0 — Ring Apron & Canvas Mat (`480 × 280 px`):**
   - High-angle 3/4 trapezoid/isometric padded canvas in warm off-white/light grey (`#d8d4cc`) with subtle overhead spotlight falloff and stitched seam lines.
   - Deep navy-blue pleated ring apron skirt along the front and side edges.
2. **Layer 1 — Back Corner Posts & Turnbuckles:**
   - Top-left and top-right steel ring posts with red, white, and blue padded turnbuckles.
3. **Layer 2 — Back & Side Ring Ropes (3-state animated):**
   - Top rope (Red), Middle rope (White), Bottom rope (Blue).
   - **3 animation frames per rope set:** `taut` (idle), `flex_out` (Irish Whip rebound impact), `rebound_snap` (elastic return).
4. **Layer 3 — Y-Sorted Wrestlers & Ground Shadows:**
   - Wrestlers drawn by foot-Y coordinate (`anchor_y`) with soft dark oval shadows directly beneath their feet/bodies.
5. **Layer 4 — Front Ropes & Front Corner Posts (Foreground Occlusion):**
   - Drawn *over* wrestlers standing near the bottom edge of the ring, with clean crisp thickness so characters stay readable through the 3 ropes.

---

## 5. Generated Concept Art

- Wrestler Animation Sprite Sheet: [wrestlers_sprite_sheet.png](file:///D:/FrontPageSportsProWrestling/assets/wrestlers_sprite_sheet.png)
- Ring & Two-Wrestler Matchup Sheet: [ring_and_matchup_sheet.png](file:///D:/FrontPageSportsProWrestling/assets/ring_and_matchup_sheet.png)
