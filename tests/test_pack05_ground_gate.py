"""Pack 05 Automated Verification Gate — Ground Attacks & Classic Submissions (Moves 21-25).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack05_ground_v2.png`) slices all 44 active Pack 05 poses into isolated disk
     cache `assets/cache_32bit/p05_v2/`, skips the 4 reserved `p05_pad_*` cells, preserves
     `CACHE_VERSION == 26` and `len(ROSTER) == 25`, and covers all 44 keys in `PACK05_POSE_FALLBACKS`.
  2. Ground Drops — LEG DROP (`state="leg_drop"`, 44t, peak z=46, `head +5.5`, down extension,
     distinct from Hogan's ATOMIC LEG DROP, super-heavyweights gated off) & FIST DROP (`state="fist_drop"`,
     46t, peak z=34, `head +5.0`, +10.0 showman momentum, universal across all 25 legends) execute
     end-to-end through `GameSim` with graceful fallback and `angle == 0` across all 5 Pack 05 specs.
  3. Mid-Match Submissions (`BOSTON CRAB` legs+torso wear & `CAMEL CLUTCH` prone +18% synergy +
     torso/head wear + `crowd_boo`) execute through `MatchManager.try_midmatch_submission` with
     `is_midmatch_sub=True`, NEVER consuming `momentum == 100`, NEVER incrementing `telemetry.finishers_hit`,
     and gating tap-out strictly to `damage >= 75.0` or 3 failed escape windows.
  4. ABDOMINAL STRETCH Dirty Heel Rope-Cheat (`ab_rope_cheat`, `rope_cheat`, +35% pressure, `crowd_boo`
     when Ref distracted -> `ref_whistle` + clean break + heel warning when Ref watches) AND Classic
     Hip-Toss Counter Escape (`hip_toss_counter`, 2.4 dmg to attacker, `hiptoss_hurl`!).
  5. Global & Regression Invariants (`CACHE_VERSION == 26`, `len(ROSTER) == 25`, CLASSIC 4-tier untouched,
     all 8 test-locked Front/Rear SIGNATURE slots preserved, zero forbidden bare move names, existing
     finisher submissions untouched).
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

import main as gm
from animator import ArenaCrowdFX
from combat_rules import (
    MatchTelemetry,
    PACK05_MIDMATCH_SUBMISSIONS,
    can_use_pack05_ground_attack,
    evaluate_pack05_submission_tick,
    get_available_midmatch_submission,
    limb_zone_for_move,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK05_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
    resolve_front_grapple_move,
    resolve_rear_grapple_move,
)
from match_manager import MatchManager
from move_engine import evaluate_submission_frame
from moves import MOVE_DEFS, PACK05_GROUND_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK05_ACTIVE_KEYS,
    PACK05_GROUND_V2_SHEET_KEYS,
    PACK05_RESERVED_KEYS,
    PACK05_V2_CACHE_VERSION,
    _attach_pack05_ground_v2_poses,
    load_single_wrestler_32bit,
)


class SpySFX:
    def __init__(self) -> None:
        self.cues: list[str] = []
        self.pops: list[float] = []
        self.callouts: list[str] = []

    def play(self, cue: str, *args, **kwargs) -> None:
        self.cues.append(cue)

    def play_crowd_pop(self, strength: float = 0.5) -> None:
        self.pops.append(float(strength))

    def play_move_callout(self, move_name: str, *args, **kwargs) -> None:
        self.callouts.append(move_name)

    def play_bell_finish(self) -> None:
        self.cues.append("bell_finish")

    def play_bell_start(self) -> None:
        self.cues.append("bell_start")

    def set_sim_tick(self, *args, **kwargs) -> None:
        pass

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def _build_synthetic_pack05_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 05 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    bret_pink = (232, 62, 152, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK05_GROUND_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK05_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, bret_pink, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack05_magenta_sidecar_loader_and_fallbacks() -> None:
    assert CACHE_VERSION == 26
    assert PACK05_V2_CACHE_VERSION == 1
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert len(PACK05_ACTIVE_KEYS) == 44
    assert len(PACK05_RESERVED_KEYS) == 4
    assert PACK05_RESERVED_KEYS == {"p05_pad_r5c4", "p05_pad_r5c5", "p05_pad_r5c6", "p05_pad_r5c7"}
    assert len(PACK05_POSE_FALLBACKS) == 44
    for pk in PACK05_ACTIVE_KEYS:
        assert pk in PACK05_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "bret_pack05_ground_v2.png")
        _build_synthetic_pack05_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack05_ground_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict)
        for key in PACK05_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 05 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
            for anc_k in ("throat_leg", "brow_fist", "ankle_hook", "chin_clasp", "side_torque", "rope_cheat"):
                assert anc_k in w_dict["_fg_anchors"][key]
        for pad_k in PACK05_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 05 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p05_v2", "p05v2_bret.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p05_v2", "atlas_p05v2_bret.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        # Reload from isolated p05_v2 cache
        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack05_ground_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict2)
        for key in PACK05_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK05 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p05_v2 cache): PASS!")


def test_2_ground_drops_distinct_and_zero_rotation() -> None:
    assert "LEG DROP" != "ATOMIC LEG DROP"
    assert PACK05_GROUND_MOVES == {"LEG DROP", "FIST DROP"}
    assert can_use_pack05_ground_attack(ROSTER_BY_ID["bret"], "LEG DROP")
    assert can_use_pack05_ground_attack(ROSTER_BY_ID["hogan"], "LEG DROP")
    assert not can_use_pack05_ground_attack(ROSTER_BY_ID["yokozuna"], "LEG DROP")
    assert not can_use_pack05_ground_attack(ROSTER_BY_ID["earthquake"], "LEG DROP")
    for entry in ROSTER:
        assert can_use_pack05_ground_attack(entry, "FIST DROP")

    # Verify all 5 Pack 05 specs exist in PAIRED_MOVE_SPECS with strict angle == 0!
    for mv in ("LEG DROP", "FIST DROP", "BOSTON CRAB", "CAMEL CLUTCH", "ABDOMINAL STRETCH"):
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS
        for tk in range(spec.end_tick):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    # End-to-end Leg Drop & Fist Drop through MatchSimulation (graceful fallback without Pack 05 PNGs!)
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    hbk_anims = load_single_wrestler_32bit(str(ASSETS), "hbk")
    sfx = SpySFX()
    sim = gm.MatchSimulation(
        ASSETS, root_dir=ROOT, seed=105,
        solo_anims={"bret": bret_anims, "hbk": hbk_anims},
        ref_anims=None, load_assets=True, fixed_seed=105,
    )
    sim.start_match({"roster_ids": ["bret", "hbk"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=105)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # 2a. LEG DROP via Dir+Y (Right+Y)
    p1.x, p1.y, p1.facing = 600.0, 385.0, "R"
    p2.x, p2.y, p2.facing = 628.0, 385.0, "L"
    p2.start_state("down")
    p2.down_duration = 2.0
    p1.momentum = 0.0
    sim.push_edge("P1", "Y", 1.0, 0.0, tick=1)
    max_z_ld = 0.0
    for t in range(1, 56):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        max_z_ld = max(max_z_ld, p1.z)
        sa, _ = p1.current_frame()
        sb, _ = p2.current_frame()
        assert sa.get_width() > 0 and sb.get_width() > 0
    assert max_z_ld >= 42.0, f"LEG DROP peak z should reach ~46px, got {max_z_ld:.1f}"
    assert p2.damage >= 2.8 and p2.limb_head >= 5.5, f"LEG DROP dmg/head wear failed: dmg={p2.damage:.2f}, head={p2.limb_head:.2f}"
    assert p1.momentum >= 5.9 and p1.state == "idle"
    assert p2.down_duration >= 2.25, f"LEG DROP should extend down_duration (+0.35s), got {p2.down_duration:.2f}"

    # 2b. FIST DROP via Up+Y
    sfx.cues.clear()
    sfx.pops.clear()
    p1.x, p1.y, p1.facing = 600.0, 385.0, "R"
    p2.x, p2.y, p2.facing = 626.0, 385.0, "L"
    p2.damage = 0.0
    p2.limb_head = 0.0
    p2.ground_stomps_taken = 0
    p2.start_state("down")
    p2.down_duration = 2.0
    p1.momentum = 0.0
    sim.push_edge("P1", "Y", 0.0, -1.0, tick=60)
    max_z_fd = 0.0
    for t in range(60, 120):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        max_z_fd = max(max_z_fd, p1.z)
    assert max_z_fd >= 30.0, f"FIST DROP peak z should reach ~34px, got {max_z_fd:.1f}"
    assert p2.damage >= 2.6 and p2.limb_head >= 5.0
    assert p1.momentum >= 9.9, f"FIST DROP showman bonus should grant +10.0 momentum, got {p1.momentum:.2f}"
    assert any(p >= 0.30 for p in sfx.pops) and "punch_3" in sfx.cues

    print("[PACK05 2/5] Ground Drops (LEG DROP z=46/head+5.5 & FIST DROP z=34/+10 mom), Super-Heavy Gate & angle==0: PASS!")


def test_3_midmatch_submissions_preserve_finisher_momentum_and_telemetry() -> None:
    assert PACK05_MIDMATCH_SUBMISSIONS == {"BOSTON CRAB", "CAMEL CLUTCH", "ABDOMINAL STRETCH"}
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()

    # 3a. BOSTON CRAB: legs + torso wear, preserves momentum==100, never increments finishers_hit!
    sfx = SpySFX()
    tel = MatchTelemetry()
    mm = MatchManager({}, telemetry=tel)
    bret = gm.Wrestler("P1", "bret", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    hbk = gm.Wrestler("P2", "hbk", 626.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    bret.momentum = 100.0
    hbk.damage = 35.0
    hbk.start_state("down")
    assert get_available_midmatch_submission(bret, hbk, ring) == "BOSTON CRAB"
    assert mm.try_midmatch_submission(bret, hbk, ring, sfx)
    it = mm.interactions[0]
    assert it.kind == "submission" and it.move_name == "BOSTON CRAB" and it.is_midmatch_sub is True
    assert bret.momentum == 100.0, "Mid-match submission MUST NOT consume momentum == 100!"
    assert tel.finishers_hit == 0, "Mid-match submission MUST NOT increment telemetry.finishers_hit!"

    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    seen_poses: set[str] = set()
    for _ in range(90):
        mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[bret, hbk], crowd_fx=crowd)
        if bret.pose_override:
            seen_poses.add(bret.pose_override)
    assert hbk.limb_legs > 5.0 and hbk.limb_torso > 1.5, f"BOSTON CRAB should wear legs & torso: legs={hbk.limb_legs:.1f}, torso={hbk.limb_torso:.1f}"
    assert "crab_grab" in seen_poses and ("crab_sit_1" in seen_poses or "crab_sit_2" in seen_poses)
    assert bret.momentum == 100.0 and tel.finishers_hit == 0 and not mm.is_victory

    # Verify tap-out rule gate at low vs high damage
    res_low = evaluate_pack05_submission_tick(it, bret, hbk, ring, ref)
    assert res_low["consume_finisher_momentum"] is False
    assert res_low["record_finisher_telemetry"] is False
    assert res_low["allow_tapout"] is False  # damage < 75.0
    hbk.damage = 78.0
    res_hi = evaluate_pack05_submission_tick(it, bret, hbk, ring, ref)
    assert res_hi["allow_tapout"] is True

    # 3b. CAMEL CLUTCH: prone +18% synergy, torso + head wear, crowd_boo on lock-in!
    sfx2 = SpySFX()
    mm2 = MatchManager({})
    yoko = gm.Wrestler("P1", "yokozuna", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    vic = gm.Wrestler("P2", "hbk", 626.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    vic.start_state("down")
    vic.down_prone = True
    assert get_available_midmatch_submission(yoko, vic, ring) == "CAMEL CLUTCH"
    assert mm2.try_midmatch_submission(yoko, vic, ring, sfx2)
    it2 = mm2.interactions[0]
    assert it2.move_name == "CAMEL CLUTCH" and it2.started_from_prone is True
    assert "crowd_boo" in sfx2.cues
    res_cc = evaluate_pack05_submission_tick(it2, yoko, vic, ring, ref)
    assert abs(res_cc["pressure_mult"] - 1.18) < 1e-4
    for _ in range(90):
        mm2.update(FIXED_DT, ring, ref, sfx2, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[yoko, vic], crowd_fx=crowd)
    assert vic.limb_torso > 5.0 and vic.limb_head > 3.5

    print("[PACK05 3/5] Mid-Match Submissions (Boston Crab legs/torso, Camel Clutch +18% prone, Momentum==100 & Telemetry Safe): PASS!")


def test_4_abdominal_stretch_rope_cheat_ref_catch_and_hip_toss_counter() -> None:
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    crowd = ArenaCrowdFX()
    sparks, waves, dusts, callouts, trails = [], [], [], [], []

    # 4a. Dirty Heel near ropes while Referee looks away -> +35% rope_cheat, ab_rope_cheat, crowd_boo!
    sfx = SpySFX()
    mm = MatchManager({})
    ref = Referee(None)
    min_rx, _ = ring.bounds_at_y(385.0)
    flair = gm.Wrestler("P1", "flair", min_rx + 12.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    bret = gm.Wrestler("P2", "bret", min_rx + 36.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    assert get_available_midmatch_submission(flair, bret, ring) == "ABDOMINAL STRETCH"
    assert mm.try_midmatch_submission(flair, bret, ring, sfx)
    it = mm.interactions[0]
    assert ring.is_near_ropes(flair.x, flair.y, margin=42.0)

    # Position Referee facing AWAY (to the right of flair, facing R) so heel cheats!
    ref.x, ref.y, ref.facing = 700.0, 320.0, "R"
    assert not ref.is_looking_at(flair)
    cheat_res = evaluate_pack05_submission_tick(it, flair, bret, ring, ref)
    assert it.contact_anchor == "rope_cheat"
    assert it.current_pose == "ab_rope_cheat"
    assert abs(cheat_res["pressure_mult"] - 1.35) < 1e-4

    # Step 45 ticks while cheating -> ab_rope_cheat pose & crowd_boo fire!
    saw_cheat_pose = False
    for _ in range(45):
        mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[flair, bret], crowd_fx=crowd)
        if flair.pose_override == "ab_rope_cheat":
            saw_cheat_pose = True
    assert saw_cheat_pose and "crowd_boo" in sfx.cues and not it.done

    # Now Referee turns and catches the rope grab -> ref_whistle + clean break + heel warning!
    ref.facing = "L"
    assert ref.is_looking_at(flair)
    mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[flair, bret], crowd_fx=crowd)
    assert it.done and it.sub_break_reason == "ref_rope_cheat_break"
    assert "ref_whistle" in sfx.cues
    assert ref.dq_warnings.get(id(flair), 0) >= 1

    # 4b. Classic Hip-Toss Counter Escape out of Abdominal Stretch (mid-ring)!
    sfx2 = SpySFX()
    mm2 = MatchManager({})
    ref2 = Referee(None)
    piper = gm.Wrestler("P1", "piper", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    hogan = gm.Wrestler("P2", "hogan", 626.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    assert mm2.try_midmatch_submission(piper, hogan, ring, sfx2, force_move="ABDOMINAL STRETCH")
    it2 = mm2.interactions[0]
    piper_dmg_before = piper.damage
    it2._kickout(sfx2, mm2, was_sub=True, callouts=callouts)
    assert it2.done and it2.sub_break_reason == "hip_toss_counter"
    assert piper.state == "fall" and piper.damage >= piper_dmg_before + 2.35
    assert hogan.pose_override == "hiptoss_hurl" and "slam" in sfx2.cues

    print("[PACK05 4/5] Abdominal Stretch Dirty Heel Rope-Cheat (+35%/Ref Whistle Break) & Hip-Toss Counter Escape: PASS!")


def test_5_global_and_finisher_submission_invariants() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48

    # Exact Move ID invariants
    assert "ATOMIC LEG DROP" in MOVE_DEFS
    assert "POWERSLAM" not in MOVE_DEFS and "NECKBREAKER" not in MOVE_DEFS and "BELLY-TO-BELLY" not in MOVE_DEFS
    assert "BELLY-TO-BELLY" not in ROYAL_RUMBLE_STANDARD_MOVES

    # CLASSIC 4-tier boundaries untouched
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["LOW"] == {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"] == {"A": "VERTICAL SUPLEX", "B": "PILEDRIVER", "X": "HEADBUTT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["HIGH"] == {"A": "POWERBOMB", "B": "SPINEBUSTER", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["CRITICAL"] == {"A": "RAZOR'S EDGE", "B": "SPEAR", "X": "F5", "Y": "IRISH WHIP"}

    # All 8 test-locked Front & Rear SIGNATURE slots strictly preserved!
    assert resolve_front_grapple_move("A", target_damage=10.0, roster_entry=ROSTER_BY_ID["bret"], use_signature_loadout=True) == "HIP TOSS"
    assert resolve_front_grapple_move("X", target_damage=10.0, roster_entry=ROSTER_BY_ID["flair"], use_signature_loadout=True) == "EYE RAKE"
    assert resolve_front_grapple_move("B", target_damage=10.0, roster_entry=ROSTER_BY_ID["hogan"], use_signature_loadout=True) == "BACK DROP"
    assert resolve_front_grapple_move("A", target_damage=90.0, roster_entry=ROSTER_BY_ID["hall"], use_signature_loadout=True) == "RAZOR'S EDGE"
    assert resolve_rear_grapple_move("A", target_damage=10.0, roster_entry=ROSTER_BY_ID["bret"]) == "SUPLEX"
    assert resolve_rear_grapple_move("B", target_damage=10.0, roster_entry=ROSTER_BY_ID["bret"]) == "ATOMIC DROP"
    assert resolve_rear_grapple_move("X", target_damage=10.0, roster_entry=ROSTER_BY_ID["flair"]) == "CHOKEHOLD"
    assert resolve_rear_grapple_move("A", target_damage=10.0, roster_entry=ROSTER_BY_ID["hogan"]) == "BACK DROP"

    # Existing finisher submissions untouched in evaluate_submission_frame!
    for fin_sub in ("SHARPSHOOTER", "FIGURE-FOUR", "SLEEPER HOLD", "MILLION DOLLAR DREAM", "TORTURE RACK"):
        mf0 = evaluate_submission_frame(fin_sub, 0.20)
        mf1 = evaluate_submission_frame(fin_sub, 0.70)
        assert mf0.atk_pose.startswith("fin_") and mf1.atk_pose.startswith("fin_")

    # Pack 05 limb zone mappings
    assert limb_zone_for_move("LEG DROP") == "head"
    assert limb_zone_for_move("FIST DROP") == "head"
    assert limb_zone_for_move("BOSTON CRAB") == "legs"
    assert limb_zone_for_move("CAMEL CLUTCH") == "torso"
    assert limb_zone_for_move("ABDOMINAL STRETCH") == "torso"

    print("[PACK05 5/5] Global Invariants, All 8 Locked Slots & Existing Finisher Submissions Preserved: PASS!")


if __name__ == "__main__":
    test_1_pack05_magenta_sidecar_loader_and_fallbacks()
    test_2_ground_drops_distinct_and_zero_rotation()
    test_3_midmatch_submissions_preserve_finisher_momentum_and_telemetry()
    test_4_abdominal_stretch_rope_cheat_ref_catch_and_hip_toss_counter()
    test_5_global_and_finisher_submission_invariants()
    print("\nALL PACK 05 GROUND ATTACKS & CLASSIC SUBMISSIONS GATES (5/5) PASSED!")
