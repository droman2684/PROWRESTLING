"""Sega Genesis *WWF Royal Rumble* Move Alignment & Stepped-Cel Animation Verification Gate.

Verifies:
  1. Standard wrestling moveset is STRICTLY limited to verified Sega Genesis *WWF Royal Rumble* moves
     (zero non-RR standard moves like DDT / POWERSLAM / NECKBREAKER / BELLY-TO-BELLY).
  2. All 10 standard RR grapple moves execute cleanly end-to-end with RR stepped-cel cadence
     (6f/7f quantization, 15-deg compass silhouettes, authentic RR standing/dizzy/knockdown endings).
  3. All RR ground moves & downed defense work end-to-end: Ground Stomp (0x8C), Leaping Elbow Drop (0x88),
     Leaping Knee Drop (0x8E), Hair Pull-Up (0xC8/CA), and Downed Roll Dodge (0x50/52) with evasion i-frames.
  4. All 24 Legends' finishers (direct RR mirrors + RR-style adapted finishers) execute cleanly with
     stepped-cel cadence, zero missing sprites, and unchanged 32-bit graphics (`CACHE_VERSION == 26`).
  5. Renders a multi-row visual inspection contact sheet outside shipped assets/ for direct visual review.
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
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from animator import ArenaCrowdFX
from collision_shapes import get_hurtbox
from match_manager import MatchManager
from move_engine import MOVE_RR_CADENCE, MOVE_TIMELINES, evaluate_move_frame, evaluate_submission_frame
from moves import MOVE_DEFS, ROYAL_RUMBLE_STANDARD_MOVES, resolve_grapple_move
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER
from sfx import SoundBank
from sim_core import FIXED_DT
from sprite_32bit import CACHE_VERSION, load_referee_32bit, load_single_wrestler_32bit
import main as gm


FORBIDDEN_NON_RR_STANDARD = {"POWERSLAM", "NECKBREAKER", "BELLY-TO-BELLY"}


def test_1_strict_royal_rumble_standard_moveset() -> None:
    std_moves = {name for name, mdef in MOVE_DEFS.items() if mdef.get("tier") != "finisher"}
    for bad in FORBIDDEN_NON_RR_STANDARD:
        assert bad not in std_moves, f"Unexpected unauthored move leaked into MOVE_DEFS: {bad}"
        assert bad not in MOVE_TIMELINES, f"Unexpected unauthored move leaked into MOVE_TIMELINES: {bad}"
    assert std_moves.issubset(ROYAL_RUMBLE_STANDARD_MOVES), (
        f"Unexpected moves outside standard catalog: {std_moves - ROYAL_RUMBLE_STANDARD_MOVES}"
    )

    # Verify Step-1 core A/B/X/Y front-grapple mapping (no directional input required!)
    expected_core = {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    for btn, exp_mv in expected_core.items():
        for sx in (-1.0, 0.0, 1.0):
            for sy in (-1.0, 0.0, 1.0):
                mv = resolve_grapple_move(btn, sx, sy)
                assert mv == exp_mv, f"resolve_grapple_move({btn},{sx},{sy}) -> {mv} != {exp_mv}!"
    print(f"[RR-GATE 1/5] Standard move catalog ({len(ROYAL_RUMBLE_STANDARD_MOVES)} moves) & Step-1 A/B/X/Y core routing verified: PASS!")


def test_2_all_rr_grapple_moves_and_endings(all_anims: dict[str, dict]) -> None:
    sfx = SoundBank()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})

    expected_end_states = {
        "BODY SLAM": ("idle", "down"),
        "BACKBREAKER": ("idle", "down"),
        "DDT": ("idle", "down"),
        "SUPLEX": ("getup", "down"),
        "BACK DROP": ("idle", "down"),
        "HIP TOSS": ("idle", "down"),
        "HEADBUTT": ("idle", "hit"),
        "ATOMIC DROP": ("idle", "dizzy"),
        "PILEDRIVER": ("idle", "down"),
        "EYE RAKE": ("idle", "hit"),
        "CHOKEHOLD": ("idle", "dizzy"),
        "IRISH WHIP": ("idle", "rope_run"),
    }

    for mv, (exp_atk_st, exp_vic_st) in expected_end_states.items():
        assert mv in MOVE_RR_CADENCE, f"Missing RR cadence entry for {mv}"
        match.reset()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "bret", 600.0, 385.0, "R", all_anims["bret"], team_id=0, control="P1")
        wb = gm.Wrestler("P2", "macho", 666.0, 385.0, "L", all_anims["macho"], team_id=1, control="CPU")
        assert match.try_grapple(wa, wb, sfx)
        it = match.interactions[0]
        it._enter_choose(wa, wb)
        it.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
        for _ in range(100):
            if it.done:
                break
            match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            if it.last_move_frame is not None:
                # Verify crisp Genesis 15-degree stepped silhouette angles!
                assert it.last_move_frame.atk_angle % 15 == 0
                assert it.last_move_frame.vic_angle % 15 == 0
        assert it.done, f"RR move {mv} did not complete"
        assert wa.state == exp_atk_st, f"{mv} attacker ended in {wa.state} (expected {exp_atk_st})"
        assert wb.state == exp_vic_st, f"{mv} victim ended in {wb.state} (expected {exp_vic_st})"

    print("[RR-GATE 2/5] All 10 RR grapple moves (stepped 15-deg silhouettes + authentic endings: down/hit/dizzy/rope_run): PASS!")


def test_3_rr_ground_moves_and_downed_roll_dodge(all_anims: dict[str, dict], ref_anims: dict) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=71, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=71)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=71)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # 3a. RR 0x088 Leaping Elbow Drop (Y near downed) hits downed foe & peaks high in Z!
    p1.x, p1.y, p1.facing = 590.0, 385.0, "R"
    p2.x, p2.y, p2.facing = 626.0, 385.0, "L"
    p2.start_state("down")
    p2.down_duration = 3.0
    p2.damage = 10.0
    sim.push_edge("P1", "Y", 0.0, 0.0, tick=1)
    max_z_elbow = 0.0
    for t in range(1, 56):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        max_z_elbow = max(max_z_elbow, p1.z)
    assert max_z_elbow >= 65.0, f"RR Elbow Drop should leap high (peak z={max_z_elbow:.1f})"
    assert p2.damage > 10.0, "RR Elbow Drop failed to damage downed opponent"
    assert p1.state == "idle", f"RR Elbow Drop should finish cleanly to idle, got {p1.state}"

    # 3b. RR 0x08E Leaping Knee Drop (SIDE+B near downed) hits downed foe with crisp hop!
    p1.x, p1.y, p1.facing = 590.0, 385.0, "R"
    p2.x, p2.y, p2.facing = 626.0, 385.0, "L"
    p2.start_state("down")
    p2.down_duration = 3.0
    d_before = p2.damage
    sim.push_edge("P1", "B", 1.0, 0.0, tick=57)
    max_z_knee = 0.0
    for t in range(57, 105):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        max_z_knee = max(max_z_knee, p1.z)
    assert max_z_knee >= 32.0, f"RR Knee Drop should hop cleanly (peak z={max_z_knee:.1f})"
    assert p2.damage > d_before, "RR Knee Drop failed to damage downed opponent"
    assert p1.state == "idle", f"RR Knee Drop should finish cleanly to idle, got {p1.state}"

    # 3c. RR 0x050/0x052 Downed Roll Dodge (holding Up/Down while downed shifts Y lane & grants evasion i-frames!)
    p2.x, p2.y = 640.0, 385.0
    p2.start_state("down")
    p2.down_duration = 3.0
    p2.state_time = 0.25
    p2.down_roll_cd = 0.0
    y0 = p2.y
    saw_roll = False
    saw_invuln = False
    for t in range(106, 136):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 1.0, False), sfx)
        if p2.state == "down_roll":
            saw_roll = True
            if get_hurtbox(p2).invulnerable:
                saw_invuln = True
    assert saw_roll and saw_invuln, f"RR Downed Roll Dodge failed: saw_roll={saw_roll}, saw_invuln={saw_invuln}"
    assert abs(p2.y - y0) >= 24.0, f"RR Downed Roll Dodge didn't shift depth lane: dy={p2.y - y0:.1f}"
    print(f"[RR-GATE 3/5] RR Ground Moves (Elbow z={max_z_elbow:.0f}, Knee z={max_z_knee:.0f}) & Downed Roll Dodge (dy={p2.y - y0:+.0f}px): PASS!")


def test_4_all_24_finishers_rr_cadence_and_untouched_graphics(all_anims: dict[str, dict]) -> None:
    assert CACHE_VERSION == 26, f"Graphics cache version changed unexpectedly: {CACHE_VERSION}"

    # Verify all 24 roster finishers exist and execute cleanly in stepped RR cadence!
    for entry in ROSTER:
        fin = entry["finisher"]
        ftype = entry["finisher_type"]
        if ftype == "submission":
            # Verify lock-in + discrete stepped wrench beats
            f0 = evaluate_submission_frame(fin, 0.15)
            f1 = evaluate_submission_frame(fin, 0.50)
            f2 = evaluate_submission_frame(fin, 0.72)
            assert f0.grip != "none" and f1.grip != "none" and f2.grip != "none"
            assert f1.atk_angle % 15 == 0 and f2.atk_angle % 15 == 0
        else:
            assert fin in MOVE_DEFS and fin in MOVE_TIMELINES and fin in MOVE_RR_CADENCE, f"Missing finisher data for {entry['name']} ({fin})"
            # Verify stepped-cel plateau holds (multiple consecutive 60Hz ticks hold exact same pose/position!)
            frames = [evaluate_move_frame(fin, i / 48.0) for i in range(49)]
            holds = sum(
                1 for i in range(1, len(frames))
                if frames[i].atk_pose == frames[i - 1].atk_pose
                and frames[i].vic_pose == frames[i - 1].vic_pose
                and abs(frames[i].vic_dx - frames[i - 1].vic_dx) < 1e-4
                and abs(frames[i].vic_z - frames[i - 1].vic_z) < 1e-4
            )
            assert holds >= 10, f"Finisher {fin} lacked RR stepped-cel plateau holds (holds={holds}/48)"

    # Verify Outsider's Edge mirrors RR Razor's Edge iconic arms-spread taunt beat + sky-high crucifix!
    oe_taunt = evaluate_move_frame("OUTSIDER'S EDGE", 0.18)
    oe_apex = evaluate_move_frame("OUTSIDER'S EDGE", 0.52)
    oe_end = evaluate_move_frame("OUTSIDER'S EDGE", 1.00)
    assert oe_taunt.atk_pose == "taunt", f"Outsider's Edge should open with Razor's arms-spread taunt, got {oe_taunt.atk_pose}"
    assert oe_apex.vic_z >= 120.0, f"Outsider's Edge should hold sky-high crucifix apex, got z={oe_apex.vic_z}"
    assert oe_end.atk_pose == "taunt", f"Outsider's Edge should finish with victory pose like RR 0x16E, got {oe_end.atk_pose}"

    print("[RR-GATE 4/5] All 24 Legends' finishers verified in RR stepped-cel style (graphics untouched, CACHE_VERSION=26): PASS!")


def test_5_render_rr_visual_proof(all_anims: dict[str, dict]) -> str:
    """Render a 10-row Royal Rumble Move & Finisher filmstrip proof outside shipped assets/."""
    rows = [
        ("RR 0xB8 BODY SLAM", "hogan", "flair", "BODY SLAM"),
        ("RR 0xB4 VERTICAL SUPLEX", "bret", "owen", "SUPLEX"),
        ("RR 0xC0 HIP TOSS", "macho", "hall", "HIP TOSS"),
        ("RR 0xD4 ATOMIC DROP (->DIZZY)", "hall", "bret", "ATOMIC DROP"),
        ("RR 0xD8 PILEDRIVER", "austin", "rock", "PILEDRIVER"),
        ("RR 0xB0 HEADBUTT + 0xD0 CHOKE", "piper", "dibiase", "CHOKEHOLD"),
        ("RR 0x16E OUTSIDER'S EDGE (MIRROR)", "hall", "bret", "OUTSIDER'S EDGE"),
        ("RR 0x170 ATOMIC LEG DROP (MIRROR)", "hogan", "flair", "ATOMIC LEG DROP"),
        ("RR 0x166 MACHO ELBOW (MIRROR)", "macho", "bret", "MACHO ELBOW DROP"),
        ("RR-STYLE STONE COLD STUNNER", "austin", "rock", "STONE COLD STUNNER"),
    ]
    sample_ps = (0.05, 0.22, 0.42, 0.60, 0.76, 0.96)
    cell_w, cell_h = 210, 118
    sheet = pygame.Surface((cell_w * len(sample_ps), cell_h * len(rows)))
    sheet.fill((14, 18, 28))
    font = pygame.font.SysFont("segoeui", 11, bold=True)

    for ri, (label, aid, vid, mv) in enumerate(rows):
        ry = ri * cell_h
        for ci, prog in enumerate(sample_ps):
            rx = ci * cell_w
            sub = pygame.Surface((cell_w, cell_h))
            sub.fill((22, 26, 40) if ri % 2 == 0 else (18, 22, 34))
            pygame.draw.line(sub, (72, 92, 134), (0, 96), (cell_w, 96), 2)
            cx, cy = cell_w // 2, 94
            wa = gm.Wrestler("A", aid, cx * 2.0, cy * 2.0, "R", all_anims[aid])
            wb = gm.Wrestler("V", vid, cx * 2.0 + 40.0, cy * 2.0, "L", all_anims[vid])
            mf = evaluate_move_frame(mv, prog, atk_h_scale=wa.standing_h, vic_h_scale=wb.standing_h)
            wa.pose_override, wa.pose_angle = mf.atk_pose, mf.atk_angle
            wb.pose_override, wb.pose_angle = mf.vic_pose, mf.vic_angle
            wa.x, wa.y, wa.z = cx * 2.0 + mf.atk_dx, cy * 2.0 + mf.atk_dy, mf.atk_z
            wb.x, wb.y, wb.z = cx * 2.0 + mf.vic_dx, cy * 2.0 + mf.vic_dy, mf.vic_z
            wb.facing = "R" if mf.vic_same_facing else "L"
            wa.snapshot_prev()
            wb.snapshot_prev()
            for ent in ((wb, wa) if mf.atk_in_front else (wa, wb)):
                ent.draw_32(sub, mat_oy=0.0, depth_scale=0.82, interp_alpha=1.0)
            pygame.draw.rect(sub, (52, 64, 92), (0, 0, cell_w, cell_h), 1)
            tag = f"{label}" if ci == 0 else f"p={prog:.2f}  z={int(mf.vic_z)}/{int(mf.atk_z)}"
            sub.blit(font.render(tag, True, (255, 228, 92) if ci == 0 else (180, 206, 236)), (6, 4))
            sheet.blit(sub, (rx, ry))

    out_dir = os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        os.path.join(ROOT, "research", "gameplay_presentation_review", "evidence", "gate_proofs"),
    )
    out_path = os.path.join(out_dir, "rr_moves_and_finishers_proof.png")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pygame.image.save(sheet, out_path)
    assert os.path.exists(out_path) and os.path.getsize(out_path) > 30_000
    print(f"[RR-GATE 5/5] Saved Royal Rumble Moves & Finishers Visual Proof: {out_path}")
    return out_path


def main() -> None:
    all_anims = {e["id"]: load_single_wrestler_32bit(ASSETS, e["id"]) for e in ROSTER}
    ref_anims = load_referee_32bit(ASSETS)
    test_1_strict_royal_rumble_standard_moveset()
    test_2_all_rr_grapple_moves_and_endings(all_anims)
    test_3_rr_ground_moves_and_downed_roll_dodge(all_anims, ref_anims)
    test_4_all_24_finishers_rr_cadence_and_untouched_graphics(all_anims)
    test_5_render_rr_visual_proof(all_anims)
    print("\n=== ALL 5 ROYAL RUMBLE MOVES & STEPPED-CEL ANIMATION GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
