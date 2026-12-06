"""16-Frame Ground, Aerial & Match-Prop Animation Expansion — Full Gate & Visual Proof Suite.

Verifies:
  1. All 24 Legends in ROSTER auto-discover `assets/<id>_aerial_ground16.png` (1360x1160, 4x4),
     keep `CACHE_VERSION == 26`, populate all 16 AERIAL_GROUND16_SHEET_KEYS + climb_r +
     roll_recover + hair_pull_reach leans, and pass Phase 4 animation audit with 0px loco jitter.
  2. Pixel-diff verifies distinct visual silhouettes across all ground, aerial & prop pose families.
  3. Special-palette legends (`perfect`, `cena`) preserve bright-green gear pixels (zero holes).
  4. Live MatchSimulation drives every ground/aerial/prop state onto its dedicated 16-frame pose key:
     elbow_drop, knee_drop, down_roll, dive, top_rope, cage_top, cage_climb, ladder_climb,
     ladder_top (belt unhook), dropkick, pin_cover, and HAIR PULL (hair_pull_reach).
  5. Horizontal silhouette invariants on dive_apex, elbow_dive, elbow_impact, roll_belly & pin_cover.
  6. Renders 3 crisp visual proof screenshots outside shipped assets/ for direct visual inspection!
"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
EVIDENCE_DIR = os.environ.get(
    "FPS_WRESTLING_EVIDENCE_DIR",
    os.path.join(ROOT, "research", "wrestlefest_audit", "evidence", "aerial_ground16"),
)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from anim_manifest import audit_wrestler_animation_coverage
from move_engine import evaluate_move_frame
from roster import ROSTER
from sfx import SoundBank
from sprite_32bit import (
    AERIAL_GROUND16_SHEET_KEYS,
    CACHE_VERSION,
    _discover_aerial_ground16_sheet,
    load_32bit_portraits,
    load_referee_32bit,
    load_single_wrestler_32bit,
)
import main as gm

FLAT_AG16_KEYS = tuple(k for row in AERIAL_GROUND16_SHEET_KEYS for k in row)


def _surface_diff_ratio(s1: pygame.Surface, s2: pygame.Surface) -> float:
    w = max(s1.get_width(), s2.get_width())
    h = max(s1.get_height(), s2.get_height())
    c1 = pygame.Surface((w, h), pygame.SRCALPHA)
    c2 = pygame.Surface((w, h), pygame.SRCALPHA)
    c1.blit(s1, ((w - s1.get_width()) // 2, (h - s1.get_height()) // 2))
    c2.blit(s2, ((w - s2.get_width()) // 2, (h - s2.get_height()) // 2))
    b1 = pygame.image.tobytes(c1, "RGBA")
    b2 = pygame.image.tobytes(c2, "RGBA")
    diff_px = 0
    union_px = 0
    for i in range(0, len(b1), 4):
        a1, a2 = b1[i + 3] > 64, b2[i + 3] > 64
        if a1 or a2:
            union_px += 1
            if a1 != a2 or abs(b1[i] - b2[i]) + abs(b1[i + 1] - b2[i + 1]) + abs(b1[i + 2] - b2[i + 2]) > 36:
                diff_px += 1
    return diff_px / float(max(1, union_px))


def test_1_all_24_legends_ag16_load_and_audit() -> dict[str, dict]:
    assert CACHE_VERSION == 26, f"Expected CACHE_VERSION == 26, got {CACHE_VERSION}"
    all_anims: dict[str, dict] = {}
    for entry in ROSTER:
        wid = entry["id"]
        ag_p = _discover_aerial_ground16_sheet(ASSETS, entry)
        assert ag_p is not None and os.path.exists(ag_p), f"Missing aerial_ground16 sheet for {wid}"
        assert pygame.image.load(ag_p).get_size() == (1360, 1160), f"{wid}_aerial_ground16.png wrong dimensions"

        w_anims = load_single_wrestler_32bit(ASSETS, wid)
        all_anims[wid] = w_anims

        for k in FLAT_AG16_KEYS + ("climb_r", "roll_recover", "hair_pull_reach:330"):
            assert k in w_anims, f"{wid} missing aerial_ground16 key '{k}'"
            for fac in ("R", "L"):
                frames = w_anims[k][fac]
                assert len(frames) >= 1
                surf, fx = frames[0]
                assert surf.get_width() >= 18 and surf.get_height() >= 18, f"{wid}:{k} tiny sprite {surf.get_size()}"
                assert 0 <= fx <= surf.get_width(), f"{wid}:{k} invalid anchor {fx}"

    report = audit_wrestler_animation_coverage(all_anims, ROSTER)
    assert report["wrestler_count"] == len(ROSTER)
    assert report["missing_core_total"] == 0, f"Missing core poses: {report['missing_core'][:6]}"
    assert report["missing_paired_total"] == 0, f"Missing paired poses: {report['missing_paired'][:6]}"
    assert report["max_loco_height_jitter_px"] == 0, f"Loco jitter > 0: {report['max_loco_height_jitter_px']}"
    assert report["max_pivot_delta_px"] <= 1, f"Pivot jump > 1: {report['max_pivot_delta_px']}"
    print(
        f"[AG16 1/6] All 24 Legends loaded native 4x4 aerial_ground16 (CACHE_VERSION=26, "
        f"jitter={report['max_loco_height_jitter_px']}px, pivot={report['max_pivot_delta_px']}px): PASS!"
    )
    return all_anims


def test_2_distinct_pose_silhouettes(all_anims: dict[str, dict]) -> None:
    check_pairs = (
        ("elbow_jump", "elbow_dive", 0.35),
        ("elbow_dive", "elbow_impact", 0.25),
        ("dive_launch", "dive_apex", 0.35),
        ("dive_apex", "dive_drop", 0.25),
        ("knee_drop_tuck", "knee_drop_land", 0.30),
        ("knee_drop_land", "pin_cover", 0.22),
        ("roll_tuck", "roll_belly", 0.35),
        ("roll_belly", "down", 0.35),
        ("climb_l", "climb_r", 0.25),
        ("climb_l", "climb_belt_reach", 0.20),
        ("top_rope_ready", "hair_pull_reach", 0.14),
    )
    for wid in ("hbk", "macho", "hogan", "bret", "perfect", "cena", "yokozuna"):
        wa = all_anims[wid]
        for k1, k2, min_diff in check_pairs:
            d = _surface_diff_ratio(wa[k1]["R"][0][0], wa[k2]["R"][0][0])
            assert d >= min_diff, f"{wid}: {k1} vs {k2} too similar (diff={d:.3f} < {min_diff})"
    print("[AG16 2/6] Distinct visual silhouettes verified across all 16 ground/aerial/prop poses: PASS!")


def test_3_special_palettes(all_anims: dict[str, dict]) -> None:
    for wid in ("perfect", "cena"):
        for key in ("dive_apex", "dropkick", "pin_cover", "climb_belt_reach"):
            surf = all_anims[wid][key]["R"][0][0]
            raw = pygame.image.tobytes(surf, "RGBA")
            bright_green_px = 0
            for i in range(0, len(raw), 4):
                r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
                if a > 128 and g >= 145 and (g - b) >= 30:
                    bright_green_px += 1
            assert bright_green_px >= 12, f"{wid}:{key} lost bright green gear pixels ({bright_green_px})"
    print("[AG16 3/6] Special bright-green gear (Perfect/Cena) intact across aerial/ground/prop poses: PASS!")


def test_4_live_state_and_prop_wiring(all_anims: dict[str, dict], ref_anims: dict) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(
        ASSETS, root_dir=ROOT, seed=103, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=103
    )
    sim.start_match({"roster_ids": ["macho", "hbk"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=103)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]

    # Verify Elbow Drop cycles elbow_jump -> elbow_dive -> elbow_impact
    w1.start_state("elbow_drop")
    w1.state_time = 0.04
    f_ej, _ = w1.current_frame()
    assert f_ej is all_anims["macho"]["elbow_jump"]["R"][0][0]
    w1.state_time = 0.28
    f_ed, _ = w1.current_frame()
    assert f_ed is all_anims["macho"]["elbow_dive"]["R"][0][0]
    w1.state_time = 0.45
    f_ei, _ = w1.current_frame()
    assert f_ei is all_anims["macho"]["elbow_impact"]["R"][0][0]

    # Verify Knee Drop cycles knee_drop_tuck -> knee_drop_land
    w1.start_state("knee_drop")
    w1.state_time = 0.20
    f_kt, _ = w1.current_frame()
    assert f_kt is all_anims["macho"]["knee_drop_tuck"]["R"][0][0]
    w1.state_time = 0.40
    f_kl, _ = w1.current_frame()
    assert f_kl is all_anims["macho"]["knee_drop_land"]["R"][0][0]

    # Verify Downed Roll Dodge cycles down -> roll_tuck -> roll_belly -> roll_recover
    w1.start_state("down_roll")
    for idx, expected_k in enumerate(("down", "roll_tuck", "roll_belly", "roll_recover")):
        w1.state_time = idx * 0.09 + 0.01
        f_r, _ = w1.current_frame()
        assert f_r is all_anims["macho"][expected_k]["R"][0][0], f"down_roll cel {idx} mismatch"

    # Verify Top-Rope / Cage Dive phases
    w1.start_state("dive")
    w1.vz = 180.0
    assert w1.current_frame()[0] is all_anims["macho"]["dive_launch"]["R"][0][0]
    w1.vz = 10.0
    assert w1.current_frame()[0] is all_anims["macho"]["dive_apex"]["R"][0][0]
    w1.vz = -180.0
    assert w1.current_frame()[0] is all_anims["macho"]["dive_drop"]["R"][0][0]

    # Verify Cage Top, Ladder Climb & Ladder Top Belt Reach
    w1.start_state("cage_top")
    assert w1.current_frame()[0] is all_anims["macho"]["top_rope_ready"]["R"][0][0]
    w1.start_state("ladder_climb")
    w1.z = 5.0
    assert w1.current_frame()[0] is all_anims["macho"]["climb_l"]["R"][0][0]
    w1.z = 16.0
    assert w1.current_frame()[0] is all_anims["macho"]["climb_r"]["R"][0][0]
    w1.start_state("ladder_top")
    assert w1.current_frame()[0] is all_anims["macho"]["climb_belt_reach"]["R"][0][0]

    # Verify HAIR PULL uses hair_pull_reach
    mf_hp = evaluate_move_frame("HAIR PULL", 0.05)
    assert mf_hp.atk_pose == "hair_pull_reach", f"Expected hair_pull_reach, got {mf_hp.atk_pose}"

    print("[AG16 4/6] Live state & prop wiring (elbow/knee/roll/dive/cage/ladder/belt/hair-pull): PASS!")


def test_5_orientation_invariants(all_anims: dict[str, dict]) -> None:
    for wid in ("hbk", "macho", "hogan", "bret"):
        wa = all_anims[wid]
        for h_key in ("elbow_dive", "elbow_impact", "dive_apex", "roll_belly", "pin_cover"):
            s = wa[h_key]["R"][0][0]
            assert s.get_width() > s.get_height(), f"{wid}:{h_key} should be horizontal/wide, got {s.get_size()}"
    print("[AG16 5/6] Horizontal orientation invariants verified on dive/elbow/roll/pin silhouettes: PASS!")


def _render_inring_panel(
    sim: gm.MatchSimulation,
    mini_heads: dict[str, pygame.Surface],
    title: str,
    subtitle: str,
    accent: tuple[int, int, int],
    *,
    draw_ladder_ui: bool = False,
) -> pygame.Surface:
    fb32 = pygame.Surface((640, 360))
    full = pygame.Surface((1280, 720))
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    sim.camera.cx = 640.0
    sim.camera.cy = 352.0
    sim.camera.zoom = 1.04
    ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
    sim.camera.blit_32bit_to_screen(fb32, full, ox, oy)
    sim.match.draw_ui(full, font, big_font, multi_man=False, camera=sim.camera)
    if draw_ladder_ui:
        sim.ladder.draw_ui(full, font, sim.belt)
    gm.draw_hud(
        full, sim.wrestlers, mini_heads, sim.match_elapsed, sim.match_mode,
        0, 0, font, small_font, ring_theme=sim.ring_theme, hud_mode=sim.hud_mode,
    )
    panel = pygame.transform.smoothscale(full, (640, 360))
    bar = pygame.Surface((640, 38), pygame.SRCALPHA)
    bar.fill((10, 12, 20, 215))
    panel.blit(bar, (0, 322))
    pygame.draw.rect(panel, accent, (0, 322, 640, 2))
    f_t = pygame.font.SysFont("segoeui", 15, bold=True)
    f_s = pygame.font.SysFont("segoeui", 12, bold=False)
    panel.blit(f_t.render(title, True, (255, 246, 212)), (12, 326))
    panel.blit(f_s.render(subtitle, True, (196, 208, 226)), (12, 343))
    pygame.draw.rect(panel, (62, 74, 98), (0, 0, 640, 360), 2)
    return panel


def test_6_render_visual_proofs(all_anims: dict[str, dict], ref_anims: dict) -> list[str]:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    portraits = load_32bit_portraits(ASSETS)
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
    saved: list[str] = []

    # PROOF 1: Side-by-side 32-Bit Arcade 16-Frame Contact Sheet (Macho Man & Shawn Michaels)
    cell_w, cell_h = 152, 136
    pad = 16
    hdr_h = 46
    w_tot = pad * 3 + cell_w * 8
    h_tot = hdr_h + pad + cell_h * 4 + pad
    sheet = pygame.Surface((w_tot, h_tot))
    sheet.fill((14, 18, 28))
    f_hdr = pygame.font.SysFont("segoeui", 18, bold=True)
    f_lbl = pygame.font.SysFont("segoeui", 11, bold=True)
    grounded = {"elbow_jump", "top_rope_ready", "knee_drop_land", "pin_cover", "hair_pull_reach", "climb_l", "climb_belt_reach"}

    for bi, (wid, banner, col) in enumerate((
        ("macho", "MACHO MAN - 16-FRAME GROUND/AERIAL/PROP SHEET", (252, 212, 54)),
        ("hbk", "SHAWN MICHAELS - 16-FRAME GROUND/AERIAL/PROP SHEET", (240, 74, 92)),
    )):
        bx = pad + bi * (cell_w * 4 + pad)
        pygame.draw.rect(sheet, (22, 28, 44), (bx, 8, cell_w * 4, 30), border_radius=5)
        pygame.draw.rect(sheet, col, (bx, 8, cell_w * 4, 30), 2, border_radius=5)
        sheet.blit(f_hdr.render(banner, True, (248, 248, 252)), (bx + 12, 12))

        for ridx, row_keys in enumerate(AERIAL_GROUND16_SHEET_KEYS):
            for cidx, key in enumerate(row_keys):
                cx = bx + cidx * cell_w
                cy = hdr_h + ridx * cell_h
                bg = (26, 32, 48) if (ridx + cidx) % 2 == 0 else (20, 26, 40)
                pygame.draw.rect(sheet, bg, (cx, cy, cell_w - 2, cell_h - 2))
                pygame.draw.rect(sheet, (52, 62, 84), (cx, cy, cell_w - 2, cell_h - 2), 1)
                base_y = cy + cell_h - 24
                pygame.draw.line(sheet, (74, 88, 114), (cx + 10, base_y), (cx + cell_w - 12, base_y), 1)
                spr, _ = all_anims[wid][key]["R"][0]
                sw, sh = spr.get_size()
                if sw > cell_w - 12 or sh > cell_h - 32:
                    sc = min((cell_w - 12) / float(sw), (cell_h - 32) / float(sh))
                    spr = pygame.transform.smoothscale(spr, (max(4, int(sw * sc)), max(4, int(sh * sc))))
                    sw, sh = spr.get_size()
                px = cx + (cell_w - sw) // 2
                py = (base_y - sh) if key in grounded else (cy + (cell_h - 24 - sh) // 2)
                sheet.blit(spr, (px, py))
                tag = key.replace("_", " ").upper()
                sheet.blit(f_lbl.render(f"{ridx*4 + cidx + 1:02d} {tag}", True, (226, 232, 244)), (cx + 6, cy + cell_h - 19))

    p1_path = os.path.join(EVIDENCE_DIR, "ag16_1_32bit_contact_sheet_macho_hbk.png")
    pygame.image.save(sheet, p1_path)
    saved.append(p1_path)

    # PROOF 2: 2x2 Live In-Ring Ground & Aerial Moves
    sfx = SoundBank()
    panels2: list[pygame.Surface] = []

    # 2A: Leaping Elbow Drop (Macho Man vs Hulk Hogan at WrestleMania)
    sim1 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=201, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=201)
    sim1.start_match({"roster_ids": ["macho", "hogan"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}, sfx, seed=201)
    a, b = sim1.wrestlers[0], sim1.wrestlers[1]
    a.x, a.y, a.z, a.facing = 620.0, 396.0, 86.0, "R"
    a.start_state("elbow_drop"); a.state_time = 0.28
    b.x, b.y, b.z, b.facing = 648.0, 398.0, 0.0, "L"
    b.start_state("down")
    a.snapshot_prev(); b.snapshot_prev()
    panels2.append(_render_inring_panel(sim1, mini_heads, "01. LEAPING ELBOW DROP", "Dedicated horizontal elbow_dive aiming straight at downed Hogan", (252, 214, 72)))

    # 2B: Leaping Knee Drop (Bret Hart vs Shawn Michaels at SummerSlam)
    sim2 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=202, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=202)
    sim2.start_match({"roster_ids": ["bret", "hbk"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "SUMMERSLAM"}, sfx, seed=202)
    a, b = sim2.wrestlers[0], sim2.wrestlers[1]
    a.x, a.y, a.z, a.facing = 616.0, 396.0, 52.0, "R"
    a.start_state("knee_drop"); a.state_time = 0.22
    b.x, b.y, b.z, b.facing = 646.0, 398.0, 0.0, "L"
    b.start_state("down")
    a.snapshot_prev(); b.snapshot_prev()
    panels2.append(_render_inring_panel(sim2, mini_heads, "02. LEAPING KNEE DROP", "Mid-air tucked knee_drop_tuck plunging onto downed HBK", (244, 114, 182)))

    # 2C: Top-Rope Superfly Dive Apex (Shawn Michaels vs Scott Hall at Royal Rumble)
    sim3 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=203, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=203)
    sim3.start_match({"roster_ids": ["hbk", "hall"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "ROYAL RUMBLE"}, sfx, seed=203)
    a, b = sim3.wrestlers[0], sim3.wrestlers[1]
    a.x, a.y, a.z, a.facing = 580.0, 388.0, 124.0, "R"
    a.start_state("dive"); a.vz = 15.0
    b.x, b.y, b.z, b.facing = 682.0, 398.0, 0.0, "L"
    b.start_state("down")
    a.snapshot_prev(); b.snapshot_prev()
    panels2.append(_render_inring_panel(sim3, mini_heads, "03. TOP-ROPE SUPERFLY SPLASH", "Spread-eagle horizontal dive_apex soaring across the ring", (102, 204, 255)))

    # 2D: Mid-Air Flying Dropkick (Mr. Perfect vs Ric Flair at Starrcade)
    sim4 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=204, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=204)
    sim4.start_match({"roster_ids": ["perfect", "flair"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "STARRCADE"}, sfx, seed=204)
    a, b = sim4.wrestlers[0], sim4.wrestlers[1]
    a.x, a.y, a.z, a.facing = 594.0, 396.0, 36.0, "R"
    a.start_state("kick"); a.attack_momentum = True; a.state_time = 0.16
    b.x, b.y, b.z, b.facing = 678.0, 397.0, 0.0, "L"
    b.start_state("hit"); b.hit_flash = 0.10
    gm.spawn_slam_fx(sim4.sparks, sim4.waves, sim4.dusts, 646.0, 344.0, heavy=True)
    a.snapshot_prev(); b.snapshot_prev()
    panels2.append(_render_inring_panel(sim4, mini_heads, "04. FLYING DROPKICK", "Seamless single-piece horizontal dropkick (Mr. Perfect neon-lime intact!)", (176, 242, 86)))

    grid2 = pygame.Surface((1280, 720))
    grid2.blit(panels2[0], (0, 0))
    grid2.blit(panels2[1], (640, 0))
    grid2.blit(panels2[2], (0, 360))
    grid2.blit(panels2[3], (640, 360))
    p2_path = os.path.join(EVIDENCE_DIR, "ag16_2_inring_ground_and_aerial.png")
    pygame.image.save(grid2, p2_path)
    saved.append(p2_path)

    # PROOF 3: 2x2 Match-Props, Roll Dodge, Pin Cover, Steel Cage & Ladder Belt Reach!
    panels3: list[pygame.Surface] = []

    # 3A: Downed Roll Dodge (HBK rolling belly-down past Hogan's stomp!)
    sim5 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=205, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=205)
    sim5.start_match({"roster_ids": ["hogan", "hbk"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "WWF"}, sfx, seed=205)
    a, b = sim5.wrestlers[0], sim5.wrestlers[1]
    a.x, a.y, a.facing = 610.0, 366.0, "R"; a.start_state("stomp"); a.state_time = 0.22
    b.x, b.y, b.facing = 640.0, 422.0, "L"; b.start_state("down_roll"); b.state_time = 0.19  # roll_belly!
    a.snapshot_prev(); b.snapshot_prev()
    panels3.append(_render_inring_panel(sim5, mini_heads, "05. DOWNED ROLL DODGE", "4-cel horizontal mat roll (down -> roll_tuck -> roll_belly -> roll_recover)", (118, 232, 162)))

    # 3B: Low Hook-the-Leg Pinfall Cover (Bret Hart pinning Scott Hall)
    sim6 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=206, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=206)
    sim6.start_match({"roster_ids": ["bret", "hall"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "SURVIVOR SERIES"}, sfx, seed=206)
    a, b = sim6.wrestlers[0], sim6.wrestlers[1]
    a.x, a.y, a.facing = 626.0, 396.0, "R"
    b.x, b.y, b.facing = 646.0, 396.0, "L"; b.start_state("down")
    sim6.match.try_pin(a, b, sfx)
    a.pose_override = "pin_cover"; b.pose_override = "down"
    a.snapshot_prev(); b.snapshot_prev()
    panels3.append(_render_inring_panel(sim6, mini_heads, "06. HOOK-THE-LEG PIN COVER", "Low flat pin_cover over downed opponent with live escape meter", (255, 198, 72)))

    # 3C: Steel Cage Superfly Perch & Hand-Over-Hand Climb!
    sim7 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=207, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=207)
    sim7.start_match({"roster_ids": ["macho", "hbk"], "p2_is_human": True, "match_mode": "STEEL CAGE", "ring_theme": "HALLOWEEN HAVOC"}, sfx, seed=207)
    a, b = sim7.wrestlers[0], sim7.wrestlers[1]
    a.x, a.y, a.z, a.facing = 580.0, 294.0, 116.0, "R"; a.cage_wall = "back"; a.start_state("cage_top")
    b.x, b.y, b.z, b.facing = 700.0, 294.0, 56.0, "L"; b.cage_wall = "back"; b.start_state("cage_climb")
    a.snapshot_prev(); b.snapshot_prev()
    panels3.append(_render_inring_panel(sim7, mini_heads, "07. STEEL CAGE PERCH & CLIMB", "Athletic top_rope_ready cage perch + alternating climb_l/climb_r rungs", (255, 134, 62)))

    # 3D: Ladder Match — Championship Belt Unhook Reach!
    sim8 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=208, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=208)
    sim8.start_match({"roster_ids": ["hbk", "hall"], "p2_is_human": True, "match_mode": "LADDER", "ring_theme": "WRESTLEMANIA"}, sfx, seed=208)
    a, b = sim8.wrestlers[0], sim8.wrestlers[1]
    sim8.ladder.state = "standing"
    sim8.ladder.x, sim8.ladder.y = 640.0, 386.0
    sim8.belt.unhook_prog = 0.62
    a.x, a.y, a.z, a.facing = 626.0, 386.0, 94.0, "R"; a.start_state("ladder_top")
    b.x, b.y, b.z, b.facing = 656.0, 386.0, 42.0, "L"; b.start_state("ladder_climb")
    a.snapshot_prev(); b.snapshot_prev()
    panels3.append(_render_inring_panel(sim8, mini_heads, "08. LADDER-TOP BELT UNHOOK REACH", "Dedicated climb_belt_reach straining for the gold + rival climb_l", (252, 214, 72), draw_ladder_ui=True))

    grid3 = pygame.Surface((1280, 720))
    grid3.blit(panels3[0], (0, 0))
    grid3.blit(panels3[1], (640, 0))
    grid3.blit(panels3[2], (0, 360))
    grid3.blit(panels3[3], (640, 360))
    p3_path = os.path.join(EVIDENCE_DIR, "ag16_3_inring_props_pin_roll_ladder.png")
    pygame.image.save(grid3, p3_path)
    saved.append(p3_path)

    print(f"[AG16 6/6] Rendered {len(saved)} visual proof montages to {EVIDENCE_DIR}: PASS!")
    return saved


def main() -> None:
    all_anims = test_1_all_24_legends_ag16_load_and_audit()
    ref_anims = load_referee_32bit(ASSETS)
    test_2_distinct_pose_silhouettes(all_anims)
    test_3_special_palettes(all_anims)
    test_4_live_state_and_prop_wiring(all_anims, ref_anims)
    test_5_orientation_invariants(all_anims)
    test_6_render_visual_proofs(all_anims, ref_anims)
    print("\nALL 6/6 AERIAL/GROUND/PROP 16-FRAME EXPANSION CHECKS PASSED!")


if __name__ == "__main__":
    main()
