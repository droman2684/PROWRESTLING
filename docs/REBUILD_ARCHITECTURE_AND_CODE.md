# Empire Sports Pro Wrestling 2D — Complete Graphics, Animations, Models & Gameplay Code Reference

This document contains the verified architecture, asset specs, and core source code for **Empire Sports Pro Wrestling 2D** (`src/exhibition_2d.py`, `src/arcade2d/`, `src/render3d/hud3d.py`, `src/feel_profile.py`) and the **WWF WrestleFest** ROM/arcade blend (`src/wfest/`), ready to use as a complete rebuild guide.

---

## 1. High-Level Architecture & Entrypoints

- **Primary 2D HD Game Entrypoint:** `src/exhibition_2d.py` (sets `FPSPW_PURE_2D=1`, invokes `exhibition3d.run(...)`).
- **Pure 2D HD Renderer & Assets:** `src/arcade2d/assets2d.py`, `src/arcade2d/renderer2d.py`.
- **HUD & WrestleFest Overlays:** `src/render3d/hud3d.py`.
- **Gameplay Feel & Tuning:** `src/feel_profile.py`.
- **WWF WrestleFest ROM Reproduction & Standalone Mode:** `src/wfest/` (`reference.py`, `rom_assets.py`, `combat.py`, `rumble.py`, `tag.py`, `ai.py`, `render.py`, `scenes.py`, `audio.py`, `runner.py`).
- **Build Specs:** `EmpireSportsWrestling2D.spec` (Pure 2D HD) and `WrestleFestArcade.spec` (Standalone WrestleFest).

---

## 2. Wrestler Models, Fighter Atlases & Arena Assets

### 2.1 Baked 2D Fighter Atlases (`build/arcade2d/fighters/`)
45 pre-baked fighter atlases (`<id>_meta.json` + PNG atlas), each containing **82 animation clips** (`R` authored, `L` mirrored with flipped anchor `w - ax`):
- **Roster IDs (45):**
  `andre`, `animal`, `anvil`, `ax`, `bambam`, `bossman`, `bret`, `brutus`, `bulldog`, `bundy`, `danroman`, `dibiase`, `diesel`, `duggan`, `earthquake`, `flair`, `goldust`, `hall`, `hawk`, `hbk`, `hogan`, `hollywood_hogan`, `honky`, `irs`, `jake`, `jannetty`, `luger`, `macho`, `mountie`, `nash`, `owen`, `perfect`, `razor`, `referee`, `rude`, `sid`, `slaughter`, `smash`, `sting`, `tatanka`, `tito`, `undertaker`, `vader`, `warrior`, `yokozuna`
- **82 Clip Keys per Fighter:**
  - Locomotion & Neutral: `idle`, `walk`, `run`, `block`, `rope_brace`, `hit`, `body_hit`, `dizzy`, `fall`, `down`, `getup`, `taunt`, `tie`
  - Ground/Aerial: `elbow_drop`, `leg_drop`, `knee_drop`, `fist_drop`, `dive`, `cage_climb`
  - Paired Throws/Grapples: `bodyslam_atk`, `bodyslam_vic`, `suplex_atk`, `suplex_vic`, `atk_grip`, `atk_lift`, `atk_lift_hi`, `atk_bridge`, `atk_sit`, `atk_kneel`, `atk_cover`, `atk_strike`, `atk_strike_kick`, `atk_air`, `atk_climb`, `atk_taunt`, `vic_upright`, `vic_bent`, `vic_lifted`, `vic_horizontal`, `vic_inverted`, `vic_seated`, `vic_kneel`, `vic_down`, `vic_down_face`, `vic_arc_over`, `vic_arc_face`, `vic_arc_slam`
  - Submissions/Pins/Pulls: `sub_sharp_atk`, `sub_sharp_vic`, `sub_fig4_atk`, `sub_fig4_vic`, `sub_crab_atk`, `sub_crab_vic`, `sub_sleeper_atk`, `sub_sleeper_vic`, `pin_atk`, `pin_vic`, `pull_atk`, `pull_vic`
  - Strikes: `backhand_chop`, `big_boot`, `body_punch`, `dropkick`, `flying_forearm`, `forearm_smash`, `front_kick`, `jab`, `knee_lift`, `left_hook`, `low_kick`, `open_hand_slap`, `overhead_club`, `right_hook`, `roundhouse_kick`, `running_big_boot`, `running_lariat`, `running_spear`, `side_kick`, `standing_stomp`, `straight_punch`, `superkick`, `uppercut`

### 2.2 FirePro 5×3 Source Sprite Sheets (`assets/*_firepro.png`)
All `*_firepro.png` sheets are `1376×768` or `2752×1536` chroma-green sheets arranged in a **5 columns × 3 rows** grid:
- `(row=0, col=0)`: `idle`
- `(row=0, col=1..2)`: `walk_a`, `walk_b`
- `(row=1, col=2)`: `punch`, `(1,3)`: `kick`, `(1,4)`: `grapple`
- `(row=2, col=0)`: `lift` / `celebrate` / `climb`, `(2,2)`: `slam_hit`, `(2,3)`: `downed`, `(2,4)`: `getup` / `pin`

### 2.3 Arena Plates & Projection (`build/arcade2d/arenas/arena_spec.json`)
- Plate resolution: `2048×1152`, viewport `1280×720`, 3 cheering crowd frames (`<theme>_0.png`, `_1.png`, `_2.png`) + 2 entrance plates (`<theme>_entrance_0/1.png`) for themes `wwf`, `wcw`, `nwo`, `ecw`, `tna`, `aew`.
- Key projection constants: `mat_h_in: 44.0`, `ring_half_in: 120.0`, `apron_half_in: 142.0`, `wrestler_72in_px: 326.61`, `corners_mat: {TL: [428.14, 433.5], TR: [1619.86, 433.5], BR: [1619.86, 918.22], BL: [428.14, 918.22]}`.

### 2.4 `src/arcade2d/assets2d.py`
```python
THEME_ROPE_COLORS = {
    "wwf": ((214, 42, 50), (242, 246, 252), (42, 102, 214)),
    "wcw": ((228, 192, 48), (228, 192, 48), (228, 192, 48)),
    "nwo": ((236, 238, 244), (36, 38, 46), (236, 238, 244)),
    "ecw": ((32, 34, 42), (214, 42, 50), (32, 34, 42)),
    "tna": ((222, 52, 48), (242, 244, 248), (222, 52, 48)),
    "aew": ((28, 30, 38), (28, 30, 38), (28, 30, 38)),
}

class ArenaAssets2D:
    def __init__(self) -> None:
        self.root = _arcade2d_root() / "arenas"
        self.spec: dict = json.loads((self.root / "arena_spec.json").read_text(encoding="utf-8"))
        cm = self.spec["corners_mat"]
        self.tl, self.tr, self.br, self.bl = cm["TL"], cm["TR"], cm["BR"], cm["BL"]
        self.ring_half_in = float(self.spec["ring_half_in"])
        self.mat_h_in = float(self.spec["mat_h_in"])
        self.px_per_in_z = float(self.spec["wrestler_72in_px"]) / 72.0
        self.sprite_scale = 1.04  # WrestleFest-blended hero scale

    def sim_to_screen(self, x_px: float, y_px: float, z_px: float = 0.0, outside: bool = False):
        x_in = (float(x_px) - CENTER_X) / PX_PER_IN
        y_in = -(float(y_px) - CENTER_Y) / PX_PER_IN
        z_in = float(z_px) / PX_PER_IN
        u = (x_in + self.ring_half_in) / (2.0 * self.ring_half_in)
        v = (self.ring_half_in - y_in) / (2.0 * self.ring_half_in)
        tx = self.tl[0] + (self.tr[0] - self.tl[0]) * u
        ty = self.tl[1] + (self.tr[1] - self.tl[1]) * u
        bx = self.bl[0] + (self.br[0] - self.bl[0]) * u
        by = self.bl[1] + (self.br[1] - self.bl[1]) * u
        sx = tx + (bx - tx) * v
        sy = ty + (by - ty) * v
        if outside:
            sy += self.mat_h_in * self.px_per_in_z
        sy -= z_in * self.px_per_in_z
        depth_sc = max(0.86, min(1.16, 0.92 + 0.18 * v))
        return sx, sy, depth_sc
```

---

## 3. Graphics & 5-Layer Rendering (`src/arcade2d/renderer2d.py`)

The 2D HD renderer draws onto a `2048×1152` panoramic canvas and crops/zooms a `1280×720` WrestleFest viewport (`_cam_zoom` `1.14` baseline / `1.20` on throws & pins, clamped above front-row fans with `max_vy = max(0, _arena_h - src_h - 118)`).

### 3.1 Layers
0. **Stadium Plate (`plates[c_idx]`):** Calm seated by default (`c_idx=0`), pops to `1` or `2` on big hits/pins/high heat, plus random crowd camera flashbulbs.
1. **Back & Side Spring Ropes + Tables:** `_draw_ropes(surf, front=False)` draws top/left/right ropes with spring deflection, dark ink outline (`width=9`), saturated core (`width=6`), and top specular highlight (`width=2`).
2. **Depth-Sorted Wrestlers, Paired Interactions & Referee:** Sorted by `sy_gnd + sort_bias`, with contact shadow ellipse, `P1` gold ring indicator, and `FighterBank2D.get_frame(...)` scaled by `sc * sprite_scale`.
3. **Foreground Ropes & Optional Cage / HIAC Overlay:** `_draw_ropes(surf, front=True)` and `_draw_cage_overlay(...)`.
4. **WrestleFest Impact FX:** 12-point Technos-style starburst hit sparks + dark-outlined mat shockwave rings + hitstop/screen-shake.

### 3.2 Animation Clip Resolution (`src/arcade2d/renderer2d.py`)
```python
def _resolve_throw_clips(move_name: str, progress: float, vic_z_in: float = 0.0):
    n = (move_name or "BODY SLAM").upper()
    p = max(0.0, min(1.0, float(progress)))
    if "BODY SLAM" in n or "POWERSLAM" in n:
        return "bodyslam_atk", "bodyslam_vic", p
    if "SUPLEX" in n:
        return "suplex_atk", "suplex_vic", p
    eval_name = move_name if move_name in MOVE_DEFS else "BODY SLAM"
    mf = evaluate_move_frame(eval_name, p)
    ac = MP.classify(mf.atk_pose, "atk")
    vc = MP.classify(mf.vic_pose, "vic")
    ...
    return ac, vc, p

def _resolve_solo_clip(w, is_ref: bool = False):
    st = str(getattr(w, "state", "idle"))
    if st in ("walk", "walk_toward", "walk_away", "walk_back"):
        return "walk", (anim_d / 92.0) % 1.0
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (anim_d / 136.0) % 1.0
    if st in ("punch", "kick", "clothesline", "dropkick", "stomp"):
        # Maps live_strike_id or jab/straight_punch/right_hook/big_boot/running_lariat/dropkick/standing_stomp
        ...
```

### 3.3 Socket-Locked Paired Interactions (`WrestleFest2DRenderer.render`)
- **Lock-up (`tie`):** `left_w` at `mx - 34 + sway`, `right_w` at `mx + 34 + sway`, opposing facings.
- **Throws (`phase == "throw"`):** Victim clamped within `max_sep = 54.0` during lifted/held phases (`lz > 8.0 or p < 0.72`), `los_bias = 5.0` while airborne so lifted victim renders in front of attacker.
- **Submissions (`submission`):** Sleeper (`vic.x - sgn * 16`, behind shoulders), Figure-4 (`vic.x + sgn * 34`, facing opposite), Crab/Sharpshooter (`vic.x - sgn * 24`).
- **Pins (`pin`):** Lateral perpendicular press with `+8.0` sort bias on pinner.

---

## 4. WrestleFest HUD & Overlays (`src/render3d/hud3d.py`)

When `FPSPW_PURE_2D=1`, `_draw_wrestlefest_overlays(surface, sim, t)` draws:
- **Bottom-Left `TIME MM:SS`:** Green `TIME` + yellow/gold digits.
- **Bottom-Right `CREDIT: 1`:** Arcade credit counter.
- **`GET UP!` Mash Prompt:** Cyan 12-point starburst + `GET UP!` + animated arcade hand pressing button whenever a `P1`/`P2` wrestler is in `state in ("down", "fall")` with `damage >= 40.0`.

---

## 5. Gameplay Feel & Tuning (`src/feel_profile.py`)

`CLASSIC_TUNING` (default for Pure 2D WrestleFest blend):
- `sim_style.SIM3D_WALK_SPEED = 228.0`
- `sim_style.SIM3D_TURN_RATE = math.radians(1260.0)`
- `sim_style.SIM3D_ACCEL_RATE = 38.0`
- `sim_style.SIM3D_BRAKE_TAU = 0.032`
- `sim_style.SIM3D_DAMAGE_MULT = 0.90`
- `sim_style.SIM3D_DOWN_MULT = 1.10`
- `sim_style.SIM3D_GETUP_FRESH = 0.48`, `SIM3D_GETUP_SPENT = 1.02`
- `prototype.MASH_HUMAN_MAX_HZ = 14.0`, `MASH_TIMEOUT = 2.1`, `GROUND_2D = True`
- `sim_grapple.THROW_TIME_SCALE = 0.80`, `NEEDLE_ESCAPE = True`
- `render3d.strike_library.TIME_SCALE = 0.66`

---

## 6. WWF WrestleFest (1991) ROM Decoder & Standalone Engine (`src/wfest/`)

For exact Technos `wwfwfest` ROM reference (`320×240` logical, `Fraction(15625, 272)` Hz):
- **`gfx1` (`31e12-0.ic33`):** `8×8` 4bpp tiles, 4 vertical 2-pixel strips × 8 rows.
- **`gfx2` (`ic9, ic8, ic11, ic10, ic12, ic13, ic15, ic14`):** `16×16` 4bpp sprites, `RGN_FRAC(1,4)` 1bpp planar, `TL/BL/TR/BR` quadrants.
- **`gfx3` (`31j1.ic2`, `31j0.ic1`):** `16×16` 4bpp bg/fg tiles, `RGN_FRAC(1,2)` 2bpp planar (`q = ic1 | (ic2 << 2)`).
- **Audio Pack (`assets/audio_wrestlefest/audio_pack.json`):** 52 decoded OKI M6295 / YM2151 WAVs (`wf_punch`, `wf_kick_heavy`, `wf_slam_heavy`, `wf_bell`, `wf_crowd_roar`, `wf_ref_one..three`, `wf_bgm_title/menu/intro/match/rumble/victory`).
- **Standalone 640×480 Arcade Loop (`src/wfest/`):** Fixed-tick `combat.py` + `rumble.py` (6 simultaneous + over-the-top-rope elimination) + `tag.py` (2v2 corner tag + 3-count pinfall) + `ai.py` + `render.py` + `scenes.py` (`Title` → `Game Select` → `Player Select` → `Entrance` → `Match`).

---

## 7. Packaging Specs

- **`EmpireSportsWrestling2D.spec`:** Bundles `assets/ui3d`, `assets/fonts`, `assets/audio_wrestlefest`, `assets/music`, `assets/roster_active.json`, `build/arcade2d`, with entrypoint `src/exhibition_2d.py`.
- **`WrestleFestArcade.spec`:** Bundles `assets/audio_wrestlefest`, `wfest_cache/ring_bg_320x240.png`, `wfest_cache/sprites`, with entrypoint `src/wfest_standalone.py`.
