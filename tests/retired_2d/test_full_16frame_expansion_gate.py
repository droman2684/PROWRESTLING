"""Full 7-Pack 16-Frame Animation Expansion — Master Verification Gate & Visual Showcase Suite.

Verifies ALL 7 dedicated 4x4 (16-frame) animation packs across ALL 24 Legends (168 sheets / 2,688 frames):
  1. grapple16.png         (already verified + cross-checked)
  2. aerial_ground16.png   (already verified + cross-checked)
  3. combat16.png          (6 Punch + 6 Kick + 4 Stomp)
  4. loco16.png            (8 Walk + 8 Run, 0px vertical bounce!)
  5. throws16.png          (Headbutt, Eye Rake, Chokehold, Atomic Drop, Hip Toss, Back Drop)
  6. sell_taunt16.png      (Hit/Gut/Dizzy/Corner/Rope/4-Stage Getup/Taunts/WWF Gold Belt Victory!)
  7. finisher16.png        (Bespoke 16-frame Signature Finisher per Legend — all 18 Impact + 5 Submissions!)

Checks:
  1. All 24 Legends discover and load all 7 4x4 sheets cleanly with CACHE_VERSION == 26,
     0 missing core/paired poses, max_loco_height_jitter_px == 0, max_pivot_delta_px <= 1.
  2. Distinct pixel-diff silhouettes across combat16, loco16, throws16, sell_taunt16 & finisher16.
  3. Special-palette legends (`perfect`, `cena`) preserve bright-green gear across all 5 new packs.
  4. Live MatchSimulation & move_engine choreography verify combat16 (6 punch/6 kick/4 stomp),
     loco16 (8 walk/8 run), throws16 poses in MOVE_TIMELINES, sell_taunt16 live celebrate_belt & getup,
     and bespoke fin_00..fin_13 keys across all 18 impact finishers + 5 submission finishers!
  5. `celebrate_belt` renders visible gleaming gold championship belt pixels overhead.
  6. Renders 4 high-res showcase montages to evidence dir + copies cleanly to artifact dir!
"""

from __future__ import annotations

import os
import shutil
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
EVIDENCE_DIR = os.environ.get(
    "FPS_WRESTLING_EVIDENCE_DIR",
    os.path.join(ROOT, "research", "wrestlefest_audit", "evidence", "full_16frame_expansion"),
)
ARTIFACT_DIR = os.environ.get("FPS_WRESTLING_ARTIFACT_DIR", "")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from anim_manifest import ACTION_MANIFESTS, audit_wrestler_animation_coverage
from move_engine import MOVE_TIMELINES, evaluate_move_frame, evaluate_submission_frame
from roster import ROSTER
from sfx import SoundBank
from sprite_32bit import (
    CACHE_VERSION,
    FINISHER16_SHEET_KEYS,
    SELL_TAUNT16_SHEET_KEYS,
    THROWS16_SHEET_KEYS,
    _discover_aerial_ground16_sheet,
    _discover_combat16_sheet,
    _discover_finisher16_sheet,
    _discover_grapple16_sheet,
    _discover_loco16_sheet,
    _discover_sell_taunt16_sheet,
    _discover_throws16_sheet,
    load_32bit_portraits,
    load_referee_32bit,
    load_single_wrestler_32bit,
)
import main as gm

FLAT_THROWS = tuple(k for row in THROWS16_SHEET_KEYS for k in row)
FLAT_SELL = tuple(k for row in SELL_TAUNT16_SHEET_KEYS for k in row)
FLAT_FIN = tuple(k for row in FINISHER16_SHEET_KEYS for k in row)


def _diff_ratio(s1: pygame.Surface, s2: pygame.Surface) -> float:
    w = max(s1.get_width(), s2.get_width())
    h = max(s1.get_height(), s2.get_height())
    c1 = pygame.Surface((w, h), pygame.SRCALPHA)
    c2 = pygame.Surface((w, h), pygame.SRCALPHA)
    c1.blit(s1, ((w - s1.get_width()) // 2, h - s1.get_height()))
    c2.blit(s2, ((w - s2.get_width()) // 2, h - s2.get_height()))
    b1 = pygame.image.tobytes(c1, "RGBA")
    b2 = pygame.image.tobytes(c2, "RGBA")
    diff = union = 0
    for i in range(0, len(b1), 4):
        a1, a2 = b1[i + 3] > 64, b2[i + 3] > 64
        if a1 or a2:
            union += 1
            if a1 != a2 or abs(b1[i] - b2[i]) + abs(b1[i + 1] - b2[i + 1]) + abs(b1[i + 2] - b2[i + 2]) > 36:
                diff += 1
    return diff / float(max(1, union))


def test_1_all_24_legends_all_7_packs_loaded() -> dict[str, dict]:
    assert CACHE_VERSION == 26, f"Expected CACHE_VERSION == 26, got {CACHE_VERSION}"
    all_anims: dict[str, dict] = {}
    disc_fns = (
        ("grapple16", _discover_grapple16_sheet),
        ("aerial_ground16", _discover_aerial_ground16_sheet),
        ("combat16", _discover_combat16_sheet),
        ("loco16", _discover_loco16_sheet),
        ("throws16", _discover_throws16_sheet),
        ("sell_taunt16", _discover_sell_taunt16_sheet),
        ("finisher16", _discover_finisher16_sheet),
    )
    for entry in ROSTER:
        wid = entry["id"]
        for tag, fn in disc_fns:
            p = fn(ASSETS, entry)
            assert p is not None and os.path.exists(p), f"{wid} missing {tag} sheet!"
        wa = load_single_wrestler_32bit(ASSETS, wid)
        all_anims[wid] = wa

        # Combat16 & Loco16 exact frame counts!
        assert len(wa["walk"]["R"]) == 8, f"{wid}: expected 8 walk frames, got {len(wa['walk']['R'])}"
        assert len(wa["run"]["R"]) == 8, f"{wid}: expected 8 run frames, got {len(wa['run']['R'])}"
        assert len(wa["punch"]["R"]) == 6, f"{wid}: expected 6 punch frames, got {len(wa['punch']['R'])}"
        assert len(wa["kick"]["R"]) == 6, f"{wid}: expected 6 kick frames, got {len(wa['kick']['R'])}"
        assert len(wa["stomp"]["R"]) == 4, f"{wid}: expected 4 stomp frames, got {len(wa['stomp']['R'])}"
        assert len(wa["celebrate"]["R"]) >= 2, f"{wid}: missing celebrate loop"

        for k in FLAT_THROWS + FLAT_SELL + FLAT_FIN:
            assert k in wa, f"{wid}: missing key '{k}'"
            surf, fx = wa[k]["R"][0]
            assert surf.get_width() >= 18 and surf.get_height() >= 18 and 0 <= fx <= surf.get_width()

    report = audit_wrestler_animation_coverage(all_anims, ROSTER)
    assert report["wrestler_count"] == len(ROSTER)
    assert report["missing_core_total"] == 0
    assert report["missing_paired_total"] == 0
    assert report["max_loco_height_jitter_px"] == 0, f"Loco jitter must be 0px, got {report['max_loco_height_jitter_px']}"
    assert report["max_pivot_delta_px"] <= 1
    print(
        f"[FULL16 1/6] All 24 Legends loaded ALL 7 16-frame packs (168 sheets / 2,688 frames, "
        f"CACHE_VERSION=26, jitter={report['max_loco_height_jitter_px']}px, pivot={report['max_pivot_delta_px']}px): PASS!"
    )
    return all_anims


def test_2_distinct_silhouettes_all_packs(all_anims: dict[str, dict]) -> None:
    for wid in ("hbk", "austin", "bret", "perfect", "hogan", "hall", "yokozuna"):
        wa = all_anims[wid]
        # Combat16 progression
        assert _diff_ratio(wa["punch"]["R"][0][0], wa["punch"]["R"][3][0]) >= 0.20
        assert _diff_ratio(wa["kick"]["R"][1][0], wa["kick"]["R"][3][0]) >= 0.25
        assert _diff_ratio(wa["stomp"]["R"][0][0], wa["stomp"]["R"][2][0]) >= 0.25
        # Loco16 stride variety
        assert _diff_ratio(wa["walk"]["R"][0][0], wa["walk"]["R"][5][0]) >= 0.14
        assert _diff_ratio(wa["run"]["R"][0][0], wa["run"]["R"][6][0]) >= 0.14
        # Throws16 variety
        assert _diff_ratio(wa["headbutt_cock"]["R"][0][0], wa["headbutt_smash"]["R"][0][0]) >= 0.22
        assert _diff_ratio(wa["eye_rake_wind"]["R"][0][0], wa["eye_rake_swipe"]["R"][0][0]) >= 0.22
        assert _diff_ratio(wa["atomic_scoop"]["R"][0][0], wa["atomic_knee_spike"]["R"][0][0]) >= 0.25
        assert _diff_ratio(wa["backdrop_duck"]["R"][0][0], wa["backdrop_launch"]["R"][0][0]) >= 0.30
        # Sell/Taunt16 variety + gold belt difference
        assert _diff_ratio(wa["hit_snap"]["R"][0][0], wa["gut_fold"]["R"][0][0]) >= 0.25
        assert _diff_ratio(wa["dizzy_sway_l"]["R"][0][0], wa["dizzy_sway_r"]["R"][0][0]) >= 0.20
        assert _diff_ratio(wa["getup_elbow"]["R"][0][0], wa["getup_rise"]["R"][0][0]) >= 0.30
        assert _diff_ratio(wa["celebrate_arms"]["R"][0][0], wa["celebrate_belt"]["R"][0][0]) >= 0.12
        # Finisher16 variety (setup vs climax)
        assert _diff_ratio(wa["fin_00"]["R"][0][0], wa["fin_10"]["R"][0][0]) >= 0.20
    print("[FULL16 2/6] Distinct visual silhouettes verified across Combat, Loco, Throws, Sell/Taunt & Finishers: PASS!")


def test_3_special_palettes_and_gold_belt(all_anims: dict[str, dict]) -> None:
    # Verify Mr. Perfect & John Cena preserved bright-green gear across all 5 new packs!
    for wid in ("perfect", "cena"):
        for key in ("punch", "walk", "headbutt_smash", "celebrate_belt", "fin_08"):
            surf = all_anims[wid][key]["R"][0][0]
            raw = pygame.image.tobytes(surf, "RGBA")
            green_px = sum(
                1 for i in range(0, len(raw), 4)
                if raw[i + 3] > 128 and raw[i + 1] >= 145 and (raw[i + 1] - raw[i + 2]) >= 30
            )
            assert green_px >= 10, f"{wid}:{key} lost bright green gear ({green_px})"

    # Verify celebrate_belt has gleaming gold belt pixels near top of sprite!
    for wid in ("hbk", "hogan", "bret", "austin", "hall"):
        surf = all_anims[wid]["celebrate_belt"]["R"][0][0]
        w, h = surf.get_size()
        top = surf.subsurface(pygame.Rect(0, 0, w, max(6, int(h * 0.28))))
        raw = pygame.image.tobytes(top, "RGBA")
        gold_px = sum(
            1 for i in range(0, len(raw), 4)
            if raw[i + 3] > 128 and raw[i] >= 180 and raw[i + 1] >= 140 and raw[i + 2] <= 110
        )
        assert gold_px >= 18, f"{wid}: celebrate_belt missing gold belt plate pixels ({gold_px})"
    print("[FULL16 3/6] Bright-green gear (Perfect/Cena) & gleaming gold WWF belt in celebrate_belt verified: PASS!")


def test_4_live_move_engine_and_celebrate_wiring(all_anims: dict[str, dict], ref_anims: dict) -> None:
    # 4a. Standard throws16 poses preserved in MOVE_TIMELINES (upgraded moves route to 60 Hz v2 specs in PAIRED_MOVE_SPECS)
    hb_legacy_poses = {kf[1]["ap"] for kf in MOVE_TIMELINES["HEADBUTT"]}
    assert "headbutt_cock" in hb_legacy_poses and "headbutt_smash" in hb_legacy_poses
    assert evaluate_move_frame("HEADBUTT", 0.25).atk_pose == "mg_hb_cock"
    assert evaluate_move_frame("HEADBUTT", 0.38).atk_pose == "mg_hb_contact"
    er_legacy_poses = {kf[1]["ap"] for kf in MOVE_TIMELINES["EYE RAKE"]}
    assert "eye_rake_wind" in er_legacy_poses and "eye_rake_swipe" in er_legacy_poses
    assert evaluate_move_frame("EYE RAKE", 0.10).atk_pose == "erake_wind"
    assert evaluate_move_frame("EYE RAKE", 0.52).atk_pose == "erake_swipe"
    assert evaluate_move_frame("CHOKEHOLD", 0.05).atk_pose == "choke_grab"
    ad_legacy_poses = {kf[1]["ap"] for kf in MOVE_TIMELINES["ATOMIC DROP"]}
    assert "atomic_knee_spike" in ad_legacy_poses
    assert evaluate_move_frame("ATOMIC DROP", 0.70).atk_pose.startswith("atom_")
    assert evaluate_move_frame("HIP TOSS", 0.45).atk_pose == "hiptoss_hurl"
    bd_legacy_poses = {kf[1]["ap"] for kf in MOVE_TIMELINES["BACK DROP"]}
    assert "backdrop_launch" in bd_legacy_poses
    assert evaluate_move_frame("BACK DROP", 0.45).atk_pose.startswith("bdrop_")

    # 4b. All 18 impact finishers & 5 submission finishers drive fin_00..fin_13 (or Pack 08 v2 specs) cleanly!
    pack08_v2_prefixes = {
        "STONE COLD STUNNER": "stun_",
        "SWEET CHIN MUSIC": "scm_",
        "DIAMOND CUTTER": "cut_",
    }
    for entry in ROSTER:
        fin = entry["finisher"]
        if entry["finisher_type"] == "submission":
            sf_lock = evaluate_submission_frame(fin, 0.20)
            sf_loop = evaluate_submission_frame(fin, 0.75)
            assert sf_lock.atk_pose.startswith("fin_"), f"{fin} lock pose={sf_lock.atk_pose}"
            assert sf_loop.atk_pose.startswith("fin_"), f"{fin} loop pose={sf_loop.atk_pose}"
        else:
            seen_fin = {evaluate_move_frame(fin, i / 20.0).atk_pose for i in range(21)}
            v2_pfx = pack08_v2_prefixes.get(fin)
            if v2_pfx is not None:
                legacy_fin = {kf[1]["ap"] for kf in MOVE_TIMELINES[fin] if kf[1]["ap"].startswith("fin_")}
                v2_keys = [k for k in seen_fin if k.startswith(v2_pfx)]
                assert len(legacy_fin) >= 4, f"{fin} lost legacy fin_* frames: {legacy_fin}"
                assert len(v2_keys) >= 4, f"{fin} used too few Pack 08 {v2_pfx}* frames: {seen_fin}"
            else:
                fin_keys = [k for k in seen_fin if k.startswith("fin_")]
                assert len(fin_keys) >= 4, f"{fin} used too few fin_* frames: {seen_fin}"

    # 4c. Live celebrate state plays celebrate_belt frame!
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=301, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=301)
    sim.start_match({"roster_ids": ["hbk", "hall"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=301)
    w1 = sim.wrestlers[0]
    w1.start_state("celebrate")
    w1.anim_time = ACTION_MANIFESTS["celebrate"].duration * 0.35
    surf_cel, _ = w1.current_frame()
    ref_belt = all_anims["hbk"]["celebrate_belt"]["R"][0][0]
    assert surf_cel.get_size() == ref_belt.get_size() and pygame.image.tobytes(surf_cel, "RGBA") == pygame.image.tobytes(ref_belt, "RGBA"), "Celebrate state did not display celebrate_belt!"
    print("[FULL16 4/6] Live move_engine (6 standard throws, all 24 finishers) & gold belt victory verified: PASS!")


def test_5_outsiders_edge_and_cache_invariants(all_anims: dict[str, dict]) -> None:
    assert CACHE_VERSION == 26
    oe_t = evaluate_move_frame("OUTSIDER'S EDGE", 0.18)
    oe_a = evaluate_move_frame("OUTSIDER'S EDGE", 0.52)
    oe_e = evaluate_move_frame("OUTSIDER'S EDGE", 1.00)
    assert oe_t.atk_pose == "taunt" and oe_a.vic_z >= 120.0 and oe_e.atk_pose == "taunt"
    print("[FULL16 5/6] Outsider's Edge RRROM mirror & CACHE_VERSION=26 invariants intact: PASS!")


def _render_inring_panel(
    sim: gm.MatchSimulation,
    mini_heads: dict[str, pygame.Surface],
    title: str,
    subtitle: str,
    accent: tuple[int, int, int],
) -> pygame.Surface:
    fb32 = pygame.Surface((640, 360))
    full = pygame.Surface((1280, 720))
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    sim.camera.cx = 640.0
    sim.camera.cy = 356.0
    sim.camera.zoom = 1.06
    ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
    sim.camera.blit_32bit_to_screen(fb32, full, ox, oy)
    sim.match.draw_ui(full, font, big_font, multi_man=False, camera=sim.camera)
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


def _draw_two_4x4_contact_sheet(
    left_title: str,
    left_col: tuple[int, int, int],
    left_frames: list[tuple[str, pygame.Surface]],
    right_title: str,
    right_col: tuple[int, int, int],
    right_frames: list[tuple[str, pygame.Surface]],
    out_path: str,
) -> str:
    cell_w, cell_h = 152, 136
    pad = 16
    hdr_h = 46
    sheet = pygame.Surface((pad * 3 + cell_w * 8, hdr_h + pad + cell_h * 4 + pad))
    sheet.fill((14, 18, 28))
    f_hdr = pygame.font.SysFont("segoeui", 17, bold=True)
    f_lbl = pygame.font.SysFont("segoeui", 11, bold=True)
    for bi, (banner, col, flist) in enumerate(((left_title, left_col, left_frames), (right_title, right_col, right_frames))):
        bx = pad + bi * (cell_w * 4 + pad)
        pygame.draw.rect(sheet, (22, 28, 44), (bx, 8, cell_w * 4, 30), border_radius=5)
        pygame.draw.rect(sheet, col, (bx, 8, cell_w * 4, 30), 2, border_radius=5)
        sheet.blit(f_hdr.render(banner, True, (248, 248, 252)), (bx + 12, 12))
        for idx, (lbl, spr) in enumerate(flist[:16]):
            ridx, cidx = divmod(idx, 4)
            cx, cy = bx + cidx * cell_w, hdr_h + ridx * cell_h
            bg = (26, 32, 48) if (ridx + cidx) % 2 == 0 else (20, 26, 40)
            pygame.draw.rect(sheet, bg, (cx, cy, cell_w - 2, cell_h - 2))
            pygame.draw.rect(sheet, (52, 62, 84), (cx, cy, cell_w - 2, cell_h - 2), 1)
            base_y = cy + cell_h - 24
            pygame.draw.line(sheet, (74, 88, 114), (cx + 10, base_y), (cx + cell_w - 12, base_y), 1)
            sw, sh = spr.get_size()
            if sw > cell_w - 12 or sh > cell_h - 32:
                sc = min((cell_w - 12) / float(sw), (cell_h - 32) / float(sh))
                spr = pygame.transform.smoothscale(spr, (max(4, int(sw * sc)), max(4, int(sh * sc))))
                sw, sh = spr.get_size()
            px = cx + (cell_w - sw) // 2
            py = base_y - sh
            sheet.blit(spr, (px, py))
            sheet.blit(f_lbl.render(f"{idx + 1:02d} {lbl}", True, (226, 232, 244)), (cx + 6, cy + cell_h - 19))
    pygame.image.save(sheet, out_path)
    return out_path


def test_6_render_full_showcase_proofs(all_anims: dict[str, dict], ref_anims: dict) -> list[str]:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    portraits = load_32bit_portraits(ASSETS)
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
    saved: list[str] = []

    # PROOF 1: 32-bit Combat16 (HBK) + Loco16 (Hogan) Contact Sheet
    hbk_c = (
        [(f"PUNCH {i+1}", all_anims["hbk"]["punch"]["R"][i][0]) for i in range(6)]
        + [(f"KICK {i+1}", all_anims["hbk"]["kick"]["R"][i][0]) for i in range(6)]
        + [(f"STOMP {i+1}", all_anims["hbk"]["stomp"]["R"][i][0]) for i in range(4)]
    )
    hog_l = (
        [(f"WALK {i+1}", all_anims["hogan"]["walk"]["R"][i][0]) for i in range(8)]
        + [(f"RUN {i+1}", all_anims["hogan"]["run"]["R"][i][0]) for i in range(8)]
    )
    saved.append(_draw_two_4x4_contact_sheet(
        "SHAWN MICHAELS - COMBAT-16 (6 PUNCH / 6 KICK / 4 STOMP)", (240, 74, 92), hbk_c,
        "HULK HOGAN - LOCO-16 (8 WALK / 8 RUN ZERO-BOUNCE)", (252, 212, 54), hog_l,
        os.path.join(EVIDENCE_DIR, "full16_1_combat_and_loco_sheet.png"),
    ))

    # PROOF 2: 32-bit Throws16 (HBK) + Sell/Taunt16 (HBK with Gold Belt!) Contact Sheet
    hbk_t = [(k.replace("_", " ").upper(), all_anims["hbk"][k]["R"][0][0]) for k in FLAT_THROWS]
    hbk_s = [(k.replace("_", " ").upper(), all_anims["hbk"][k]["R"][0][0]) for k in FLAT_SELL]
    saved.append(_draw_two_4x4_contact_sheet(
        "SHAWN MICHAELS - THROWS & FOULS 16 (32-BIT ARCADE)", (102, 186, 255), hbk_t,
        "SHAWN MICHAELS - SELLING, GET-UP & GOLD BELT VICTORY 16", (252, 212, 54), hbk_s,
        os.path.join(EVIDENCE_DIR, "full16_2_throws_and_sell_taunt_sheet.png"),
    ))

    # PROOF 3: 2x2 Live In-Ring Signature Finishers Showcase Across 4 PPV Arenas!
    sfx = SoundBank()
    panels3: list[pygame.Surface] = []
    fin_specs = (
        ("hbk", "hall", "SWEET CHIN MUSIC", 0.56, "WRESTLEMANIA", "01. SWEET CHIN MUSIC (HBK FINISHER-16)", "Bespoke tuning-up-the-band stomps -> high chin-shattering superkick!", (240, 74, 92), True),
        ("austin", "rock", "STONE COLD STUNNER", 0.66, "ROYAL RUMBLE", "02. STONE COLD STUNNER (AUSTIN FINISHER-16)", "Gut kick -> facelock -> explosive sit-out jawbreaker spike!", (252, 212, 54), True),
        ("bret", "owen", "SHARPSHOOTER", 0.72, "SUMMERSLAM", "03. SHARPSHOOTER (BRET SUBMISSION FINISHER-16)", "Step-through -> flip-over -> 4-beat sit-back torque wrench loop!", (244, 114, 182), False),
        ("perfect", "flair", "PERFECT-PLEX", 0.76, "STARRCADE", "04. PERFECT-PLEX (MR. PERFECT FINISHER-16)", "Fisherman hoist -> high-arching bridging pin (neon-lime gear intact!)", (176, 242, 86), True),
    )
    for aid, vid, mv, prog, arena, ttl, sub, acc, is_imp in fin_specs:
        sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=310, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=310)
        sim.start_match({"roster_ids": [aid, vid], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": arena}, sfx, seed=310)
        a, b = sim.wrestlers[0], sim.wrestlers[1]
        if is_imp:
            mf = evaluate_move_frame(mv, prog, atk_h_scale=a.standing_h, vic_h_scale=b.standing_h)
            gm.spawn_slam_fx(sim.sparks, sim.waves, sim.dusts, 640.0 + mf.vic_dx, 376.0, heavy=True)
        else:
            mf = evaluate_submission_frame(mv, prog, atk_h_scale=a.standing_h, vic_h_scale=b.standing_h)
        a.x, a.y, a.z, a.facing, a.pose_override, a.pose_angle = 640.0 + mf.atk_dx, 396.0, mf.atk_z, "R", mf.atk_pose, mf.atk_angle
        b.x, b.y, b.z, b.facing, b.pose_override, b.pose_angle = 640.0 + mf.vic_dx, 397.0, mf.vic_z, ("R" if mf.vic_same_facing else "L"), mf.vic_pose, mf.vic_angle
        a.snapshot_prev(); b.snapshot_prev()
        panels3.append(_render_inring_panel(sim, mini_heads, ttl, sub, acc))

    grid3 = pygame.Surface((1280, 720))
    grid3.blit(panels3[0], (0, 0)); grid3.blit(panels3[1], (640, 0))
    grid3.blit(panels3[2], (0, 360)); grid3.blit(panels3[3], (640, 360))
    p3 = os.path.join(EVIDENCE_DIR, "full16_3_signature_finishers_inring.png")
    pygame.image.save(grid3, p3)
    saved.append(p3)

    # PROOF 4: 2x2 Combat-16 Strike, Throws-16 Atomic Drop & Eye Rake, and Gold Belt Victory!
    panels4: list[pygame.Surface] = []

    # 4A: Combat-16 Peak Big Boot (Hulk Hogan vs Ultimate Warrior)
    s1 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=321, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=321)
    s1.start_match({"roster_ids": ["hogan", "warrior"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "WWF"}, sfx, seed=321)
    a, b = s1.wrestlers[0], s1.wrestlers[1]
    a.x, a.y, a.facing = 594.0, 396.0, "R"; a.start_state("kick"); a.state_time = ACTION_MANIFESTS["kick_boot"].duration * 0.45
    b.x, b.y, b.facing = 682.0, 397.0, "L"; b.start_state("hit"); b.state_time = 0.04; b.hit_flash = 0.12
    gm.spawn_slam_fx(s1.sparks, s1.waves, s1.dusts, 650.0, 344.0, heavy=True)
    a.snapshot_prev(); b.snapshot_prev()
    panels4.append(_render_inring_panel(s1, mini_heads, "05. COMBAT-16 PEAK BIG BOOT & HIT WHIPLASH", "Native 6-frame Big Boot peak vs Sell-16 hit_snap whiplash!", (252, 214, 72)))

    # 4B: Throws-16 Atomic Drop Knee Spike (Scott Hall vs HBK)
    s2 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=322, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=322)
    s2.start_match({"roster_ids": ["hall", "hbk"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "SURVIVOR SERIES"}, sfx, seed=322)
    a, b = s2.wrestlers[0], s2.wrestlers[1]
    mf_ad = evaluate_move_frame("ATOMIC DROP", 0.68, atk_h_scale=a.standing_h, vic_h_scale=b.standing_h)
    a.x, a.y, a.z, a.facing, a.pose_override = 640.0 + mf_ad.atk_dx, 396.0, mf_ad.atk_z, "R", mf_ad.atk_pose
    b.x, b.y, b.z, b.facing, b.pose_override = 640.0 + mf_ad.vic_dx, 395.0, mf_ad.vic_z, "R", mf_ad.vic_pose
    gm.spawn_slam_fx(s2.sparks, s2.waves, s2.dusts, 646.0, 356.0, heavy=False)
    a.snapshot_prev(); b.snapshot_prev()
    panels4.append(_render_inring_panel(s2, mini_heads, "06. THROWS-16 ATOMIC DROP KNEE SPIKE", "Dedicated atomic_knee_spike driving into vic_tailbone_hop!", (102, 204, 255)))

    # 4C: Throws-16 Eye Rake Foul (Ric Flair vs Roddy Piper at Halloween Havoc)
    s3 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=323, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=323)
    s3.start_match({"roster_ids": ["flair", "piper"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "HALLOWEEN HAVOC"}, sfx, seed=323)
    a, b = s3.wrestlers[0], s3.wrestlers[1]
    mf_er = evaluate_move_frame("EYE RAKE", 0.50, atk_h_scale=a.standing_h, vic_h_scale=b.standing_h)
    a.x, a.y, a.facing, a.pose_override = 610.0, 396.0, "R", mf_er.atk_pose
    b.x, b.y, b.facing, b.pose_override = 682.0, 397.0, "L", mf_er.vic_pose
    gm.spawn_slam_fx(s3.sparks, s3.waves, s3.dusts, 658.0, 336.0, heavy=False)
    a.snapshot_prev(); b.snapshot_prev()
    panels4.append(_render_inring_panel(s3, mini_heads, "07. THROWS-16 EYE RAKE FOUL", "Dedicated eye_rake_swipe vs blinded stagger (vic_blinded)!", (255, 134, 62)))

    # 4D: Sell/Taunt-16 Championship Gold Belt Victory (Shawn Michaels at WrestleMania!)
    s4 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=324, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=324)
    s4.start_match({"roster_ids": ["hbk", "hall"], "p2_is_human": True, "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}, sfx, seed=324)
    a, b = s4.wrestlers[0], s4.wrestlers[1]
    a.x, a.y, a.facing = 620.0, 396.0, "R"; a.start_state("celebrate"); a.anim_time = 0.30
    b.x, b.y, b.facing = 708.0, 404.0, "L"; b.start_state("down")
    s4.match.mode = "victory"; s4.match.winner = a; s4.match.flash_banner("1 - 2 - 3!  SHAWN MICHAELS WINS THE GOLD!!", 99.0)
    a.snapshot_prev(); b.snapshot_prev()
    panels4.append(_render_inring_panel(s4, mini_heads, "08. CHAMPIONSHIP GOLD BELT VICTORY", "Live `celebrate_belt` raising the Winged Eagle WWF Belt overhead!", (252, 214, 72)))

    grid4 = pygame.Surface((1280, 720))
    grid4.blit(panels4[0], (0, 0)); grid4.blit(panels4[1], (640, 0))
    grid4.blit(panels4[2], (0, 360)); grid4.blit(panels4[3], (640, 360))
    p4 = os.path.join(EVIDENCE_DIR, "full16_4_strikes_fouls_and_belt_victory.png")
    pygame.image.save(grid4, p4)
    saved.append(p4)

    # Copy all 4 showcase PNGs cleanly into artifact dir so markdown embeds work seamlessly!
    if os.path.isdir(ARTIFACT_DIR):
        for p in saved:
            shutil.copy2(p, os.path.join(ARTIFACT_DIR, os.path.basename(p)))

    print(f"[FULL16 6/6] Rendered & copied {len(saved)} full showcase montages cleanly: PASS!")
    return saved


def main() -> None:
    all_anims = test_1_all_24_legends_all_7_packs_loaded()
    ref_anims = load_referee_32bit(ASSETS)
    test_2_distinct_silhouettes_all_packs(all_anims)
    test_3_special_palettes_and_gold_belt(all_anims)
    test_4_live_move_engine_and_celebrate_wiring(all_anims, ref_anims)
    test_5_outsiders_edge_and_cache_invariants(all_anims)
    test_6_render_full_showcase_proofs(all_anims, ref_anims)
    print("\nALL 6/6 FULL 7-PACK 16-FRAME ANIMATION EXPANSION CHECKS PASSED!")


if __name__ == "__main__":
    main()
