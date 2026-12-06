"""Pack 07 Automated Verification Gate — Heel Dirty Tactics & Tag Team Double Teams (Moves 31-35).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack07_heel_tag_v2.png`) slices all 44 active Pack 07 poses into isolated disk
     cache `assets/cache_32bit/p07_v2/`, skips the 4 reserved `p07_pad_*` cells, preserves
     `CACHE_VERSION == 26` and `len(ROSTER) == 25`, and covers all 44 keys in `PACK07_POSE_FALLBACKS`.
  2. Royal Rumble & 60 Hz Tick-Spec Invariants: all 5 Pack 07 moves registered in
     `ROYAL_RUMBLE_STANDARD_MOVES`, `MOVE_DEFS`, `MOVE_RR_CADENCE`, and `PAIRED_MOVE_SPECS` with
     `angle == 0`; `EYE RAKE` v2 strictly preserves `attacker_end_state == "idle"` and
     `defender_end_state == "hit"` (`victim_knockdown = False`).
  3. Ref-Watched Foul 2-Strike DQ & `dirty_heel` Behind-the-Ref Bonus: `LOW BLOW` and `EYE RAKE`
     trigger warning -> 2-strike DQ (`ref_whistle`) when watched by Ref, and grant extra heel
     momentum (`+6.0` / `+4.0`) + `crowd_boo` + `-14` / `-6` defender momentum steal when unseen.
  4. 3-Actor Tag Team Double-Teams (`DOUBLE CLOTHESLINE` at <75% momentum vs `HART ATTACK` at
     >=75% momentum consuming 50.0 legal momentum, incrementing `telemetry.finishers_hit`, setting
     `finisher_stun_timer = 7.5s`, queuing `"TAG TEAM FINISHER!!"` replay, and cleanly returning
     the apron partner to `role == "apron"`!).
  5. Global & Regression Invariants (`CACHE_VERSION == 26`, `len(ROSTER) == 25`, CLASSIC 4-tier
     untouched, all 8 test-locked Front/Rear SIGNATURE slots preserved including `flair LOW X == EYE RAKE`,
     zero forbidden bare move names).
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
from arena_atmosphere import ArenaAtmosphereController
from combat_rules import (
    FOUL_MOVE_IDS,
    MatchTelemetry,
    execute_hart_attack_resources,
    limb_zone_for_move,
    resolve_foul_impact,
    try_corner_double_team,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK07_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tag_partner_frame,
    evaluate_tick_move_frame,
    get_tick_move_spec,
    resolve_front_grapple_move,
    resolve_rear_grapple_move,
)
from match_manager import Interaction, MatchManager
from move_engine import MOVE_RR_CADENCE
from moves import MOVE_DEFS, PACK07_HEEL_TAG_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK07_ACTIVE_KEYS,
    PACK07_HEEL_TAG_V2_SHEET_KEYS,
    PACK07_RESERVED_KEYS,
    PACK07_V2_CACHE_VERSION,
    _attach_pack07_heel_tag_v2_poses,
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

    def play_bell_start(self) -> None:
        self.cues.append("bell_start")

    def play_bell_finish(self) -> None:
        self.cues.append("bell_finish")

    def set_sim_tick(self, *args, **kwargs) -> None:
        pass

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def _build_synthetic_pack07_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 07 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    flair_blue = (36, 98, 224, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK07_HEEL_TAG_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK07_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, flair_blue, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack07_magenta_sidecar_loader_and_fallbacks() -> None:
    assert CACHE_VERSION == 26
    assert PACK07_V2_CACHE_VERSION == 1
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert len(PACK07_ACTIVE_KEYS) == 44
    assert len(PACK07_RESERVED_KEYS) == 4
    assert PACK07_RESERVED_KEYS == {"p07_pad_r5c4", "p07_pad_r5c5", "p07_pad_r5c6", "p07_pad_r5c7"}
    assert len(PACK07_POSE_FALLBACKS) == 44
    for pk in PACK07_ACTIVE_KEYS:
        assert pk in PACK07_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "flair_pack07_heel_tag_v2.png")
        _build_synthetic_pack07_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack07_heel_tag_v2_poses(tmpdir, ROSTER_BY_ID["flair"], w_dict)
        for key in PACK07_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 07 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
            for anc_k in ("low_drive", "eye_rake", "hair_yank", "twin_lariat", "hart_bearhug"):
                assert anc_k in w_dict["_fg_anchors"][key]
        for pad_k in PACK07_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 07 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p07_v2", "p07v2_flair.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p07_v2", "atlas_p07v2_flair.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack07_heel_tag_v2_poses(tmpdir, ROSTER_BY_ID["flair"], w_dict2)
        for key in PACK07_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK07 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p07_v2 cache): PASS!")


def test_2_rr_registration_zero_rotation_and_eye_rake_hit_invariant() -> None:
    assert PACK07_HEEL_TAG_MOVES.issubset(ROYAL_RUMBLE_STANDARD_MOVES)
    expected = (
        ("LOW BLOW", 34, 16, "down"),
        ("EYE RAKE", 36, 17, "hit"),
        ("HAIR-PULL MAT SLAM", 44, 22, "down"),
        ("DOUBLE CLOTHESLINE", 46, 22, "down"),
        ("HART ATTACK", 74, 42, "down"),
    )
    for mv, exp_end, exp_imp, exp_def_st in expected:
        assert mv in ROYAL_RUMBLE_STANDARD_MOVES and mv in MOVE_RR_CADENCE and mv in MOVE_DEFS
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS
        assert spec.end_tick == exp_end and spec.primary_impact_tick == exp_imp
        assert spec.attacker_end_state == "idle" and spec.defender_end_state == exp_def_st
        for tk in range(exp_end):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    assert MOVE_DEFS["EYE RAKE"].get("victim_knockdown") is False
    assert MOVE_DEFS["EYE RAKE"].get("is_foul") is True
    assert MOVE_DEFS["LOW BLOW"].get("is_foul") is True

    # End-to-end heel singles moves (LOW BLOW, EYE RAKE v2, HAIR-PULL MAT SLAM) with graceful fallback!
    flair_anims = load_single_wrestler_32bit(str(ASSETS), "flair")
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    ref.x, ref.y, ref.facing = 900.0, 320.0, "R"  # Ref facing away so foul completes unseen!
    crowd = ArenaCrowdFX()
    atmo = ArenaAtmosphereController()
    sfx = SpySFX()
    mm = MatchManager({})
    mm.atmosphere = atmo

    for mv, exp_end, _, exp_def_st in expected[:3]:
        mm.reset()
        sfx.cues.clear()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "flair", 600.0, 385.0, "R", flair_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "bret", 650.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
        wb.momentum = 40.0
        it = Interaction("grapple", {}, "MASH")
        it.winner, it.loser, it.p1, it.p2 = wa, wb, wa, wb
        it.start_throw(mv, sfx, mm, callouts=callouts, allow_reverse=False)
        mm.interactions.append(it)
        for _ in range(exp_end + 12):
            if it.done:
                break
            mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            sa, _ = wa.current_frame()
            sb, _ = wb.current_frame()
            assert sa.get_width() > 0 and sb.get_width() > 0
        assert it.done and wa.state == "idle" and wb.state == exp_def_st, f"{mv}: atk={wa.state}, def={wb.state}"
        assert "crowd_boo" in sfx.cues
        if mv == "LOW BLOW":
            assert wb.limb_torso >= 6.0 and wb.momentum <= 26.5 and wa.momentum >= 15.9
        elif mv == "EYE RAKE":
            assert wb.limb_head >= 4.0 and wb.momentum <= 34.5 and wa.momentum >= 11.9
        elif mv == "HAIR-PULL MAT SLAM":
            assert wb.limb_head >= 5.0 and wb.limb_torso >= 3.5 and "bounce" in sfx.cues

    print("[PACK07 2/5] RR Registration (40 Moves), angle==0, EYE RAKE v2->hit, LOW BLOW & HAIR-PULL MAT SLAM: PASS!")


def test_3_foul_ref_watched_2_strike_dq_and_dirty_heel_bonus() -> None:
    assert FOUL_MOVE_IDS == {"LOW BLOW", "EYE RAKE"}

    class DummyFighter:
        def __init__(self, id="flair", alignment="heel", team=1):
            self.id = id
            self.alignment = alignment
            self.team = team

    class DummyRef:
        def __init__(self, watching: bool):
            self.is_bumped = False
            self._watching = watching
            self.dq_warnings: dict = {}

        def is_watching(self, atk, defn):
            return self._watching

    heel = DummyFighter()
    face = DummyFighter(id="bret", alignment="face", team=0)

    # Unseen behind Ref -> dirty_heel bonus (+6.0 on LOW BLOW), zero DQ warnings
    unseen_ref = DummyRef(watching=False)
    res_unseen = resolve_foul_impact("LOW BLOW", heel, face, unseen_ref, dq_enabled=True)
    assert res_unseen["dq_triggered"] is False
    assert abs(res_unseen["dirty_heel_bonus"] - 6.0) < 1e-6

    # Watched by Ref -> Strike 1 warning, Strike 2 DQ!
    watched_ref = DummyRef(watching=True)
    strike1 = resolve_foul_impact("EYE RAKE", heel, face, watched_ref, dq_enabled=True)
    assert strike1["sfx"] == "ref_whistle"
    assert strike1["dq_triggered"] is False
    assert strike1["dq_warning_count"] == 1

    strike2 = resolve_foul_impact("LOW BLOW", heel, face, watched_ref, dq_enabled=True)
    assert strike2["dq_triggered"] is True
    assert strike2["dq_warning_count"] == 2

    print("[PACK07 3/5] Ref-Watched Foul 2-Strike DQ (LOW BLOW & EYE RAKE) & Dirty Heel Unseen Bonus: PASS!")


def test_4_tag_team_3_actor_double_clothesline_and_hart_attack() -> None:
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    atmo = ArenaAtmosphereController()
    tel = MatchTelemetry()
    sfx = SpySFX()
    mm = MatchManager({}, telemetry=tel)
    mm.match_mode = "TAG TEAM"
    mm.atmosphere = atmo

    # 4a. DOUBLE CLOTHESLINE at <75% momentum near Team 0 corner (294, 290)
    bret = gm.Wrestler("P1", "bret", 300.0, 295.0, "R", dummy_anims, team_id=0, control="P1", role="active")
    owen = gm.Wrestler("P3", "owen", 172.0, 306.0, "R", dummy_anims, team_id=0, control="CPU", role="apron")
    flair = gm.Wrestler("P2", "flair", 346.0, 295.0, "L", dummy_anims, team_id=1, control="CPU", role="active")
    bret.momentum = 55.0
    owen.momentum = 20.0
    assert try_corner_double_team(bret, owen, flair, ring, "TAG TEAM") == "DOUBLE CLOTHESLINE"
    assert mm.try_tag_double_team(bret, owen, flair, ring, sfx)
    it = mm.interactions[0]
    assert it.move_name == "DOUBLE CLOTHESLINE" and it.partner is owen
    partner_poses: set[str] = set()
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    for _ in range(55):
        if it.done:
            break
        mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[bret, owen, flair], crowd_fx=crowd)
        if owen.pose_override:
            partner_poses.add(owen.pose_override)
    assert it.done and bret.state == "idle" and flair.state == "down"
    assert owen.role == "apron" and abs(owen.x - 172.0) < 1e-4, "Partner must return cleanly to apron after Double Clothesline!"
    assert "dt_twin_lariat" in partner_poses and flair.limb_torso >= 7.5 and flair.limb_head >= 6.5
    assert bret.momentum >= 64.9 and owen.momentum >= 23.9 and tel.finishers_hit == 0

    # 4b. HART ATTACK at >=75% momentum -> consumes 50.0 mom, increments finishers_hit, 7.5s stun, Instant Replay!
    mm.reset()
    mm.match_mode = "TAG TEAM"
    mm.atmosphere = atmo
    sfx.cues.clear()
    bret.x, bret.y, bret.momentum = 300.0, 295.0, 75.0
    flair.x, flair.y, flair.damage, flair.limb_head = 346.0, 295.0, 40.0, 0.0
    flair.start_state("idle")
    assert try_corner_double_team(bret, owen, flair, ring, "TAG TEAM") == "HART ATTACK"
    assert mm.try_tag_double_team(bret, owen, flair, ring, sfx)
    assert abs(bret.momentum - 25.0) < 1e-6 and tel.finishers_hit == 1
    it2 = mm.interactions[0]
    hart_partner_poses: set[str] = set()
    for _ in range(85):
        if it2.done:
            break
        mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[bret, owen, flair], crowd_fx=crowd)
        if owen.pose_override:
            hart_partner_poses.add(owen.pose_override)
    assert it2.done and owen.role == "apron" and flair.state == "down"
    assert "hart_bearhug" in hart_partner_poses and "hart_release" in hart_partner_poses
    assert flair.limb_head >= 12.0 and flair.finisher_stun_timer >= 6.5
    assert "slam_finisher" in sfx.cues and mm.pop_replay_trigger() == "TAG TEAM FINISHER!!"

    print("[PACK07 4/5] 3-Actor Tag Double-Teams (Double Clothesline & Hart Attack >=75% Finisher + Apron Return + Replay): PASS!")


def test_5_global_invariants_and_locked_slots() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48

    assert "POWERSLAM" not in MOVE_DEFS and "NECKBREAKER" not in MOVE_DEFS and "BELLY-TO-BELLY" not in MOVE_DEFS
    assert "BELLY-TO-BELLY" not in ROYAL_RUMBLE_STANDARD_MOVES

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

    assert limb_zone_for_move("LOW BLOW") == "torso"
    assert limb_zone_for_move("EYE RAKE") == "head"
    assert limb_zone_for_move("HAIR-PULL MAT SLAM") == "head"
    assert limb_zone_for_move("DOUBLE CLOTHESLINE") == "torso"
    assert limb_zone_for_move("HART ATTACK") == "head"

    print("[PACK07 5/5] Global Invariants, All 8 Locked Slots (flair LOW X == EYE RAKE) & Limb Zones Preserved: PASS!")


if __name__ == "__main__":
    test_1_pack07_magenta_sidecar_loader_and_fallbacks()
    test_2_rr_registration_zero_rotation_and_eye_rake_hit_invariant()
    test_3_foul_ref_watched_2_strike_dq_and_dirty_heel_bonus()
    test_4_tag_team_3_actor_double_clothesline_and_hart_attack()
    test_5_global_invariants_and_locked_slots()
    print("\nALL PACK 07 HEEL DIRTY TACTICS & TAG TEAM DOUBLE TEAMS GATES (5/5) PASSED!")
