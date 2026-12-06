"""Phase 4 Delivery Gate #5 — Animation & Impact Verification Suite.

Validates all Phase 4 goals & Delivery Gate #5 requirements:
  1. Unified Animation Manifest drives visuals, combat active windows, root motion & one-shot timeline events
  2. All 24 Legends pass full core & paired pose coverage audit (0 missing core frames, <=1px loco jitter & pivot)
     plus explicit safe fallback when wrestler art keys are absent
  3. Shared paired-move root & dual-height-compensated grip anchors stay tight across mixed sizes (Nash vs Owen,
     Yokozuna vs HBK), both facings, ring edges, and mid-throw interruptions
  4. Signature finishers carry distinct authored silhouettes & non-generic kinds while preserving smooth entry/landing
  5. Synchronized impact feedback (SFX + hit-stop + shake + FX on same tick), Reduced Motion determinism (F6),
     and Effects-Off 6-Man readability (F7)
  6. Generates 4-panel visual review contact sheet outside shipped assets/ for direct visual inspection
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile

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

from anim_manifest import (
    ACTION_MANIFESTS,
    IMPACT_PRESETS,
    TimelineEvent,
    audit_wrestler_animation_coverage,
    drain_timeline_events,
    eval_action_frame_index,
    resolve_action_manifest,
    resolve_frame_with_fallback,
)
from collision_shapes import strike_interval_info
from match_manager import MatchManager
from move_engine import evaluate_move_frame, evaluate_move_grip_world, evaluate_submission_frame
from moves import MOVE_DEFS
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER
from sfx import SoundBank
from sim_core import FIXED_DT, InputBindings
from sprite_32bit import CACHE_VERSION, load_referee_32bit, load_single_wrestler_32bit
from animator import ArenaCrowdFX
import main as gm


class RecordingSFX(SoundBank):
    """Lightweight SoundBank wrapper capturing exact (tick, cue) emissions for sync tests."""

    def __init__(self) -> None:
        super().__init__()
        self.tick_ref = [0]
        self.events: list[tuple[int, str]] = []

    def play(self, key: str, *args, **kwargs) -> None:
        self.events.append((self.tick_ref[0], key))
        super().play(key, *args, **kwargs)

    def play_crowd_pop(self, intensity: float = 0.7) -> None:
        self.events.append((self.tick_ref[0], "crowd_pop"))
        super().play_crowd_pop(intensity=intensity)


def test_1_manifest_and_one_shot_events(all_anims: dict[str, dict]) -> None:
    # 1a. Combat active window & visual manifest share exact single source of truth
    ring = WrestlingRing(assets_dir=None)
    sfx = RecordingSFX()
    w = gm.Wrestler("P1", "bret", 520.0, 385.0, "R", all_anims["bret"], team_id=0, control="P1")

    for setup_fn, expected_id in (
        (lambda: (setattr(w, "combo_window", 0.0), w.trigger_punch(sfx)), "punch_jab"),
        (lambda: (w.start_state("idle"), setattr(w, "combo_step", 0), setattr(w, "combo_window", 0.5), w.trigger_punch(sfx)), "punch_cross"),
        (lambda: (w.start_state("idle"), setattr(w, "combo_step", 1), setattr(w, "combo_window", 0.5), w.trigger_punch(sfx)), "punch_haymaker"),
        (lambda: (w.start_state("rope_rebound"), w.trigger_punch(sfx)), "punch_clothesline"),
        (lambda: (w.start_state("idle"), w.trigger_kick(sfx)), "kick_boot"),
        (lambda: (w.start_state("rope_rebound"), w.trigger_kick(sfx)), "kick_dropkick"),
        (lambda: (w.start_state("idle"), w.trigger_stomp(w, sfx)), "stomp"),
    ):
        setup_fn()
        m = resolve_action_manifest(w)
        assert m.action_id == expected_id, f"Expected {expected_id}, got {m.action_id}"
        dur, _, lo, hi = strike_interval_info(w)
        assert abs(dur - m.duration) < 1e-6 and abs(lo - m.active_lo) < 1e-6 and abs(hi - m.active_hi) < 1e-6

    # 1b. Anticipation -> Active Extension Peak Hold -> Recovery frame shaping
    jab_m = ACTION_MANIFESTS["punch_jab"]
    n_f = len(all_anims["bret"]["punch"]["R"])
    f_startup = eval_action_frame_index(jab_m, 0.02, n_f)
    f_active_start = eval_action_frame_index(jab_m, jab_m.duration * 0.28, n_f)
    f_active_end = eval_action_frame_index(jab_m, jab_m.duration * 0.68, n_f)
    f_recovery = eval_action_frame_index(jab_m, jab_m.duration * 0.92, n_f)
    assert f_startup < f_active_start, f"Startup {f_startup} must precede peak {f_active_start}"
    assert f_active_start == f_active_end, f"Active window must hold peak contact frame ({f_active_start} vs {f_active_end})"
    assert f_recovery > f_active_end, f"Recovery {f_recovery} must retract past peak {f_active_end}"

    # 1c. One-shot timeline events fire AT MOST ONCE across normal 60 Hz ticks AND slow catch-up jumps
    evs = (TimelineEvent(0.05, "sfx", "whiff"), TimelineEvent(0.50, "cue", "mid"))
    fired_normal: set[int] = set()
    got_normal = []
    for k in range(20):
        got_normal.extend(drain_timeline_events(evs, k / 20.0, (k + 1) / 20.0, fired_normal))
    assert [e.payload for e in got_normal] == ["whiff", "mid"], f"Normal 60Hz fire mismatch: {got_normal}"

    fired_slow: set[int] = set()
    got_slow = drain_timeline_events(evs, 0.0, 1.0, fired_slow)
    got_slow.extend(drain_timeline_events(evs, 1.0, 1.5, fired_slow))
    assert [e.payload for e in got_slow] == ["whiff", "mid"], f"Slow-frame jump must fire once: {got_slow}"

    # Real Wrestler.update whiff SFX fires strictly once across normal AND giant dt!
    sfx.events.clear()
    w.start_state("idle")
    w.combo_window = 0.0
    w.trigger_punch(sfx)
    for _ in range(18):
        w.update(FIXED_DT, 0.0, 0.0, False, None, ring, sfx)
    whiffs_normal = [k for _, k in sfx.events if k == "whiff"]
    assert len(whiffs_normal) == 1, f"Expected 1 whiff at 60Hz, got {whiffs_normal}"

    sfx.events.clear()
    w.start_state("idle")
    w.combo_window = 0.0
    w.trigger_punch(sfx)
    w.update(0.30, 0.0, 0.0, False, None, ring, sfx)  # Single huge slow-frame jump
    whiffs_slow = [k for _, k in sfx.events if k == "whiff"]
    assert len(whiffs_slow) == 1, f"Expected 1 whiff on slow frame, got {whiffs_slow}"
    print("[GATE5 1/6] Unified ActionManifest (visual/hitbox/root-motion sync + 1-shot events): PASS!")


def test_2_core_actions_and_coverage_audit(all_anims: dict[str, dict]) -> dict:
    assert CACHE_VERSION == 26
    report = audit_wrestler_animation_coverage(all_anims, ROSTER)
    assert report["wrestler_count"] == len(ROSTER)
    assert report["missing_core_total"] == 0, f"Missing core poses: {report['missing_core'][:6]}"
    assert report["missing_paired_total"] == 0, f"Missing paired poses: {report['missing_paired'][:6]}"
    assert report["max_loco_height_jitter_px"] <= 1, f"Loco jitter too high: {report['max_loco_height_jitter_px']}"
    assert report["max_pivot_delta_px"] <= 1, f"Pivot jump too high: {report['max_pivot_delta_px']}"

    # Verify explicit missing-art fallback safety (partial dict + completely empty dict)
    partial_anims = {"idle": all_anims["bret"]["idle"]}
    w_part = gm.Wrestler("P1", "bret", 540.0, 385.0, "R", partial_anims)
    for st in ("walk", "punch", "kick", "dizzy", "pin_atk", "taunt"):
        w_part.start_state(st)
        fr, fx = w_part.current_frame()
        assert fr.get_width() > 0 and fr.get_height() > 0 and fx >= 0
        assert w_part.last_anim_fallback_used, f"Expected fallback flag on stripped state {st}"

    surf_ph, fx_ph, key_ph, fb_ph = resolve_frame_with_fallback({}, "nonexistent", "L", 0)
    assert fb_ph and key_ph == "__missing_placeholder__" and surf_ph.get_size() == (44, 92) and fx_ph == 22

    print(
        f"[GATE5 2/6] 24-Legend Art Coverage Audit (0 missing core/paired, max_jitter="
        f"{report['max_loco_height_jitter_px']}px, max_pivot={report['max_pivot_delta_px']}px, fallback safe): PASS!"
    )
    return report


def test_3_paired_grips_sizes_edges_and_interruption(all_anims: dict[str, dict]) -> None:
    sfx = SoundBank()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})

    # 3a. Dual-height grip compensation genuinely tightens giant-vs-cruiserweight spacing
    mf_equal = evaluate_move_frame("BODY SLAM", 0.30, atk_h_scale=1.16, vic_h_scale=1.16)
    mf_mixed = evaluate_move_frame("BODY SLAM", 0.30, atk_h_scale=1.16, vic_h_scale=0.96)
    assert mf_mixed.grip == "cradle"
    assert abs(mf_mixed.vic_dx - mf_mixed.atk_dx) < abs(mf_equal.vic_dx - mf_equal.atk_dx), (
        "Mixed giant-vs-cruiserweight grip should pull shorter victim tighter to giant's hands!"
    )
    assert mf_mixed.vic_z > mf_equal.vic_z, "Shorter victim should elevate closer to giant's cradle socket!"

    # 3b. Run core throws across mismatched builds (Nash vs Owen, Owen vs Nash, Yokozuna vs HBK),
    #     BOTH facings AND both center-ring + pressed against left/right ropes!
    pairs = (("nash", "owen"), ("owen", "nash"), ("yokozuna", "hbk"))
    core_throws = ("BODY SLAM", "SUPLEX", "BACK DROP", "HIP TOSS", "IRISH WHIP", "PILEDRIVER", "ATOMIC DROP", "HEADBUTT")
    for aid, vid in pairs:
        for mv in core_throws:
            for start_x, fac in ((620.0, "R"), (660.0, "L"), (285.0, "L"), (995.0, "R")):
                match.reset()
                sparks, waves, dusts, callouts, trails = [], [], [], [], []
                vx0 = start_x + (64.0 if fac == "R" else -64.0)
                wa = gm.Wrestler("P1", aid, start_x, 385.0, fac, all_anims[aid], team_id=0, control="P1")
                wb = gm.Wrestler("P2", vid, vx0, 385.0, "L" if fac == "R" else "R", all_anims[vid], team_id=1, control="CPU")
                wa.clamp_to_ring(ring, sfx)
                wb.clamp_to_ring(ring, sfx)
                it = match.interactions[0] if match.try_grapple(wa, wb, sfx) else None
                assert it is not None, f"Failed grapple {aid} vs {vid} at x={start_x}"
                it._enter_choose(wa, wb)
                wa.facing = fac
                sa_x, sv_x = wa.x, wb.x
                it.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
                match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
                assert abs(wa.x - sa_x) <= 22.0 and abs(wb.x - sv_x) <= 22.0, (
                    f"{aid}->{vid} {mv} edge x={start_x} frame-1 jump: da={abs(wa.x-sa_x):.1f} dv={abs(wb.x-sv_x):.1f}"
                )
                prev_vx = wb.x
                grip_samples = 0
                for _ in range(100):
                    if it.done:
                        break
                    prev_vx = wb.x
                    match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
                    assert wb.z >= -0.01 and wa.z >= -0.01
                    min_xa, max_xa = ring.bounds_at_y(wa.y)
                    min_xv, max_xv = ring.bounds_at_y(wb.y)
                    assert min_xa - 40.0 <= wa.x <= max_xa + 40.0, f"{mv} attacker clipped ring: {wa.x} not in [{min_xa},{max_xa}]"
                    assert min_xv - 40.0 <= wb.x <= max_xv + 40.0, f"{mv} victim clipped ring: {wb.x} not in [{min_xv},{max_xv}]"
                    if it.last_move_frame is not None and it.last_move_frame.grip != "none":
                        gw = evaluate_move_grip_world(it.anchor_x, it.anchor_y, wa.facing, it.last_move_frame)
                        assert gw is not None
                        grip_samples += 1
                assert it.done, f"{aid}->{vid} {mv} did not finish"
                assert grip_samples > 0, f"{mv} never reported authored grip point"
                if mv != "IRISH WHIP":
                    assert abs(wb.x - prev_vx) <= 10.0, f"{aid}->{vid} {mv} landing snap {abs(wb.x-prev_vx):.1f}px"

    # 3c. Submissions scale cleanly across giant vs cruiserweight
    for sub_mv in ("TORTURE RACK", "SLEEPER HOLD", "SHARPSHOOTER"):
        sf = evaluate_submission_frame(sub_mv, 0.85, atk_h_scale=1.16, vic_h_scale=0.96)
        assert sf.grip != "none" and sf.vic_z >= 0.0

    # 3d. Mid-throw interruption while victim is elevated transitions victim safely to airborne "fall" -> "down" -> "idle"
    match.reset()
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    wa = gm.Wrestler("P1", "nash", 600.0, 385.0, "R", all_anims["nash"], team_id=0, control="P1")
    wb = gm.Wrestler("P2", "owen", 664.0, 385.0, "L", all_anims["owen"], team_id=1, control="CPU")
    wc = gm.Wrestler("P3", "bret", 540.0, 385.0, "R", all_anims["bret"], team_id=2, control="CPU")
    assert match.try_grapple(wa, wb, sfx)
    it = match.interactions[0]
    it._enter_choose(wa, wb)
    it.start_throw("BODY SLAM", sfx, match, callouts=callouts, allow_reverse=False)
    for _ in range(22):  # Advance right to overhead apex (z > 80)
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb, wc], crowd_fx=crowd)
    assert wb.z > 60.0 and not it.impact_fired, f"Expected elevated apex, got z={wb.z:.1f}"
    broke = match.try_breakup(wc, wa, sfx, callouts)
    assert broke and it.done, "Expected clean mid-throw breakup!"
    assert wb.state == "fall" and wb.z > 60.0 and wb.pose_override is None and wb.pose_angle == 0
    assert wa.state == "hit" and wa.pose_override is None and wa.pose_angle == 0
    # Step victim smoothly to mat and back up to standing idle
    for _ in range(220):
        wb.update(FIXED_DT, 0.0, 0.0, False, None, ring, sfx)
        wa.update(FIXED_DT, 0.0, 0.0, False, None, ring, sfx)
    assert wa.state == "idle" and wb.state == "idle" and wb.z == 0.0
    print("[GATE5 3/6] Shared Paired-Move Root, Dual-Height Grips, Ring-Edge Clamping & Safe Interruption: PASS!")


def test_4_distinct_signature_silhouettes(all_anims: dict[str, dict]) -> None:
    # 4a. No signature finisher routes through generic "bodyslam" / "ddt" / "suplex" kinds anymore
    generic_kinds = {"bodyslam", "ddt", "suplex", "backdrop"}
    finisher_kinds: dict[str, str] = {}
    for mv_name, mdef in MOVE_DEFS.items():
        if mdef.get("tier") == "finisher":
            k = mdef["kind"]
            assert k not in generic_kinds, f"Signature finisher {mv_name} still uses generic kind '{k}'!"
            finisher_kinds[mv_name] = k
    assert len(finisher_kinds) >= 18

    # 4b. Quantitative silhouette divergence between signature finishers and their old generic templates
    def traj_diff(mv_a: str, mv_b: str) -> tuple[float, int]:
        max_dist = 0.0
        pose_diffs = 0
        for i in range(21):
            p = i / 20.0
            fa = evaluate_move_frame(mv_a, p)
            fb = evaluate_move_frame(mv_b, p)
            d = math.hypot(fa.atk_dx - fb.atk_dx, fa.atk_z - fb.atk_z) + math.hypot(fa.vic_dx - fb.vic_dx, fa.vic_z - fb.vic_z)
            max_dist = max(max_dist, d)
            if fa.atk_pose != fb.atk_pose or fa.vic_pose != fb.vic_pose:
                pose_diffs += 1
        return max_dist, pose_diffs

    for sig, base in (
        ("SNAKE DDT", "PILEDRIVER"),
        ("RUDE AWAKENING", "SUPLEX"),
        ("SYCHO POWERBOMB", "JACKKNIFE POWERBOMB"),
        ("PERFECT-PLEX", "SUPLEX"),
        ("OUTSIDER'S EDGE", "JACKKNIFE POWERBOMB"),
    ):
        md, pd = traj_diff(sig, base)
        assert md >= 15.0 and pd >= 2, f"{sig} too close to {base}: max_dist={md:.1f}, pose_diffs={pd}"

    # 4c. ALL 28 moves in MOVE_DEFS preserve smooth entry blend (<=22px) & zero exit snap (<=10px)
    sfx = SoundBank()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})
    for mv in MOVE_DEFS:
        match.reset()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "hogan", 600.0, 385.0, "R", all_anims["hogan"], team_id=0, control="P1")
        wb = gm.Wrestler("P2", "rock", 668.0, 385.0, "L", all_anims["rock"], team_id=1, control="CPU")
        match.try_grapple(wa, wb, sfx)
        it = match.interactions[0]
        it._enter_choose(wa, wb)
        sa_x, sv_x = wa.x, wb.x
        it.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
        assert abs(wa.x - sa_x) <= 22.0 and abs(wb.x - sv_x) <= 22.0, f"{mv} entry jump"
        prev_vx = wb.x
        for _ in range(100):
            if it.done:
                break
            prev_vx = wb.x
            match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
        assert it.done and abs(wb.x - prev_vx) <= 10.0, f"{mv} landing snap {abs(wb.x-prev_vx):.1f}"

    print(f"[GATE5 4/6] Distinct Signature Silhouettes ({len(finisher_kinds)} finishers verified, all {len(MOVE_DEFS)} smooth): PASS!")


def test_5_synchronized_impact_reduced_motion_and_6man_readability(all_anims: dict[str, dict], ref_anims: dict) -> None:
    # 5a. InputBindings config persistence for reduced_motion & effects_enabled
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump({"reduced_motion": True, "effects_enabled": False}, tf)
        cfg_p = tf.name
    try:
        ib = InputBindings(cfg_p)
        assert ib.reduced_motion is True and ib.effects_enabled is False
    finally:
        os.remove(cfg_p)

    # 5b. Identical seeded strike scenario with reduced_motion=False vs reduced_motion=True
    def run_contact(reduced: bool):
        sim = gm.MatchSimulation(
            ASSETS, root_dir=ROOT, seed=99, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=99
        )
        sim.reduced_motion = reduced
        sfx = RecordingSFX()
        sim.start_match({"roster_ids": ["bret", "owen"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=99)
        p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
        p1.x, p1.y = 580.0, 385.0
        p2.x, p2.y = 636.0, 385.0
        p1.snapshot_prev()
        p2.snapshot_prev()
        sim.push_edge("P1", "A", 0.0, 0.0, tick=1)
        fb = pygame.Surface((640, 360))
        max_ox = 0
        max_bob = 0
        max_flashes = 0
        max_zoom = 1.0
        impact_tick = None
        for t in range(1, 35):
            sfx.tick_ref[0] = t
            sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            ox, oy = sim.render_frame_32(fb, interp_alpha=1.0)
            max_ox = max(max_ox, abs(ox), abs(oy))
            max_bob = max(max_bob, abs(sim.crowd_fx.crowd_bob_y))
            max_flashes = max(max_flashes, len(sim.crowd_fx.flashes))
            max_zoom = max(max_zoom, sim.camera.zoom)
            if impact_tick is None and sim.impact_log:
                impact_tick = sim.impact_log[-1]["tick"]
                assert sim.hit_stop > 0.0, "Hit-stop must trigger on exact impact tick!"
                assert p1.impact_hold_timer > 0.0, "Attacker impact pose hold must trigger on exact impact tick!"
                assert any(tk == impact_tick and key.startswith("punch_") for tk, key in sfx.events), (
                    f"Impact SFX must fire on exact contact tick {impact_tick}, saw {sfx.events}"
                )
        return sim.state_snapshot(), impact_tick, max_ox, max_bob, max_flashes, max_zoom

    snap_norm, tick_norm, ox_norm, _, _, _ = run_contact(False)
    snap_red, tick_red, ox_red, bob_red, fl_red, z_red = run_contact(True)
    assert tick_norm is not None and tick_norm == tick_red
    assert snap_norm == snap_red, "Reduced motion MUST NOT alter deterministic gameplay state!"
    assert ox_norm > 0, "Normal mode should produce hit-stop buzz / camera shake"
    assert ox_red == 0 and bob_red == 0 and fl_red == 0 and abs(z_red - 1.0) < 1e-6, (
        f"Reduced motion leaked motion: ox={ox_red}, bob={bob_red}, flashes={fl_red}, zoom={z_red}"
    )

    # 5c. 6-Man Brawl readability with effects OFF vs ON (both render cleanly & visibly differ when FX are active)
    sim6 = gm.MatchSimulation(
        ASSETS, root_dir=ROOT, seed=77, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=77
    )
    sfx6 = SoundBank()
    sim6.start_match(
        {"roster_ids": ["hogan", "macho", "bret", "hbk", "nash", "rock"], "p2_is_human": False, "match_mode": "6-MAN BRAWL"},
        sfx6,
        seed=77,
    )
    # Trigger active combat + sparks in the crowded 6-man scene
    for t in range(1, 55):
        sim6.step_fixed_tick(t, (1.0, 0.0, False), (0.0, 0.0, False), sfx6)
    # Guarantee visible impact FX are live in the frame for A/B comparison
    sim6.sparks.append(gm.HitSpark(640.0, 340.0, heavy=True))
    sim6.waves.append(gm.Shockwave(640.0, 385.0, heavy=True))
    fb_fx_on = pygame.Surface((640, 360))
    fb_fx_off = pygame.Surface((640, 360))
    sim6.effects_enabled = True
    sim6.render_frame_32(fb_fx_on, interp_alpha=1.0)
    sim6.effects_enabled = False
    sim6.render_frame_32(fb_fx_off, interp_alpha=1.0)
    b_on = pygame.image.tobytes(fb_fx_on, "RGB")
    b_off = pygame.image.tobytes(fb_fx_off, "RGB")
    assert b_on != b_off, "F7 effects_enabled toggle must visibly hide/show impact FX!"
    print("[GATE5 5/6] Synchronized Impact, Reduced Motion Determinism (F6) & 6-Man FX Toggle (F7): PASS!")


def test_6_render_phase4_visual_proof(all_anims: dict[str, dict], ref_anims: dict) -> str:
    """Render 4-panel visual review contact sheet outside shipped assets/ for direct inspection."""
    sheet = pygame.Surface((1280, 720))
    sheet.fill((12, 16, 24))
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small = pygame.font.SysFont("segoeui", 11, bold=True)
    sfx = SoundBank()

    def blit_panel(sub640: pygame.Surface, dest_xy: tuple[int, int], title: str) -> None:
        px, py = dest_xy
        panel = pygame.transform.scale(sub640, (624, 344))
        sheet.blit(panel, (px + 8, py + 8))
        pygame.draw.rect(sheet, (72, 138, 232), (px + 8, py + 8, 624, 344), 2, border_radius=6)
        pill = pygame.Rect(px + 14, py + 12, 612, 22)
        pygame.draw.rect(sheet, (12, 16, 26), pill, border_radius=4)
        sheet.blit(font.render(title, True, (255, 228, 86)), (px + 22, py + 14))

    # Panel 1: Core Strike Active Extension + F1 Overlay (Bret vs Owen)
    sim1 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=11, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=11)
    sim1.start_match({"roster_ids": ["bret", "owen"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=11)
    sim1.debug_collision = True
    p1, p2 = sim1.wrestlers[0], sim1.wrestlers[1]
    p1.x, p1.y = 582.0, 385.0
    p2.x, p2.y = 648.0, 385.0
    p1.snapshot_prev()
    p2.snapshot_prev()
    p1.trigger_punch(sfx)
    p1.state_time = ACTION_MANIFESTS["punch_jab"].duration * 0.45  # Exact mid-active extension!
    fb1 = pygame.Surface((640, 360))
    sim1.render_frame_32(fb1, interp_alpha=1.0)
    blit_panel(fb1, (0, 0), "1. MANIFEST ACTIVE EXTENSION HOLD + F1 OVERLAY (BRET VS OWEN)")

    # Panel 2: Mixed-Size Paired Grip Alignment (Nash lifting Owen with F1 Cyan Shared Root + Grip Crosshair!)
    sim2 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=12, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=12)
    sim2.start_match({"roster_ids": ["nash", "owen"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=12)
    sim2.debug_collision = True
    na, ow = sim2.wrestlers[0], sim2.wrestlers[1]
    na.x, na.y = 606.0, 385.0
    ow.x, ow.y = 668.0, 385.0
    sim2.match.try_grapple(na, ow, sfx)
    it2 = sim2.match.interactions[0]
    it2._enter_choose(na, ow)
    it2.start_throw("BODY SLAM", sfx, sim2.match, allow_reverse=False)
    for _ in range(18):  # Mid-cradle lift into overhead press
        sim2.match.update(FIXED_DT, sim2.ring, sim2.ref, sfx, sim2.sparks, sim2.waves, sim2.dusts, sim2.callouts, sim2.trails, sim2._spawn_slam_fx, wrestlers=sim2.wrestlers, crowd_fx=sim2.crowd_fx)
    fb2 = pygame.Surface((640, 360))
    sim2.render_frame_32(fb2, interp_alpha=1.0)
    blit_panel(fb2, (640, 0), "2. MIXED-SIZE GRIP ANCHOR (NASH 1.16x VS OWEN 0.96x — CYAN ROOT/GRIP)")

    # Panel 3: Distinct Signature Silhouettes Showcase (4 authored moments side-by-side)
    fb3 = pygame.Surface((640, 360))
    fb3.fill((18, 22, 34))
    pygame.draw.line(fb3, (64, 82, 118), (12, 295), (628, 295), 2)
    sig_showcase = [
        ("jake", "bret", "SNAKE DDT", 0.22, "SNAKE DDT (TAUNT)", 72),
        ("rude", "owen", "RUDE AWAKENING", 0.46, "RUDE AWAKENING", 214),
        ("sid", "hbk", "SYCHO POWERBOMB", 0.80, "SYCHO SIT-OUT", 362),
        ("perfect", "bret", "PERFECT-PLEX", 0.88, "PERFECT BRIDGE", 554),
    ]
    for aid, vid, mv, prog, lbl, cx in sig_showcase:
        cy = 290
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
        order = (wb, wa) if mf.atk_in_front else (wa, wb)
        for ent in order:
            ent.draw_32(fb3, mat_oy=0.0, depth_scale=1.0, interp_alpha=1.0)
        lt = small.render(lbl, True, (224, 236, 250))
        fb3.blit(lt, (cx - lt.get_width() // 2, 308))
    blit_panel(fb3, (0, 360), "3. DISTINCT AUTHORED SIGNATURE SILHOUETTES (PHASE 4)")

    # Panel 4: 6-Man Brawl Split Readability — LEFT: FX OFF (F7) | RIGHT: FX ON
    sim4 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=55, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=55)
    sim4.start_match({"roster_ids": ["hogan", "macho", "bret", "hbk", "nash", "rock"], "p2_is_human": False, "match_mode": "6-MAN BRAWL"}, sfx, seed=55)
    for t in range(1, 70):
        sim4.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    sim4.sparks.append(gm.HitSpark(800.0, 330.0, heavy=True))
    sim4.waves.append(gm.Shockwave(800.0, 385.0, heavy=True))
    fb4_off = pygame.Surface((640, 360))
    fb4_on = pygame.Surface((640, 360))
    sim4.effects_enabled = False
    sim4.render_frame_32(fb4_off, interp_alpha=1.0)
    sim4.effects_enabled = True
    sim4.render_frame_32(fb4_on, interp_alpha=1.0)
    fb4 = pygame.Surface((640, 360))
    fb4.blit(fb4_off, (0, 0), pygame.Rect(0, 0, 320, 360))
    fb4.blit(fb4_on, (320, 0), pygame.Rect(320, 0, 320, 360))
    pygame.draw.line(fb4, (255, 224, 72), (320, 0), (320, 360), 2)
    fb4.blit(small.render("FX OFF (F7)", True, (112, 244, 180)), (16, 334))
    fb4.blit(small.render("FX ON", True, (255, 212, 86)), (576, 334))
    blit_panel(fb4, (640, 360), "4. 6-MAN READABILITY: EFFECTS OFF (LEFT) VS EFFECTS ON (RIGHT)")

    out_dir = os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        os.path.join(ROOT, "research", "gameplay_presentation_review", "evidence", "gate_proofs"),
    )
    out_path = os.path.join(out_dir, "phase4_animation_impact_proof.png")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pygame.image.save(sheet, out_path)
    assert os.path.exists(out_path) and os.path.getsize(out_path) > 20_000
    print(f"[GATE5 6/6] Saved Phase 4 Visual Proof Contact Sheet: {out_path}")
    return out_path


def main() -> None:
    all_anims = {e["id"]: load_single_wrestler_32bit(ASSETS, e["id"]) for e in ROSTER}
    ref_anims = load_referee_32bit(ASSETS)
    test_1_manifest_and_one_shot_events(all_anims)
    test_2_core_actions_and_coverage_audit(all_anims)
    test_3_paired_grips_sizes_edges_and_interruption(all_anims)
    test_4_distinct_signature_silhouettes(all_anims)
    test_5_synchronized_impact_reduced_motion_and_6man_readability(all_anims, ref_anims)
    test_6_render_phase4_visual_proof(all_anims, ref_anims)
    print("\nALL 6 PHASE 4 DELIVERY GATE #5 (ANIMATION GATE) CHECKS PASSED!")


if __name__ == "__main__":
    main()
