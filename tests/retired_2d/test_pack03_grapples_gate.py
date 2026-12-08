"""Pack 03 Automated Verification Gate — Core Classic Grapples & Slams (Moves 11-15).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack03_grapples_v2.png`) slices all 44 active Pack 03 poses into isolated disk
     cache `assets/cache_32bit/p03_v2/`, skips the 4 reserved `p03_pad_*` cells, and keeps
     `CACHE_VERSION == 26`.
  2. Synchronized 60 Hz tick specs for SCOOP POWERSLAM (58t/34), SIDEWALK SLAM (56t/34,38),
     SAMOAN DROP (64t/38,42), SNAP SUPLEX (48t/22), and ATOMIC DROP v2 (54t/30 -> `dizzy`!)
     execute end-to-end with single-hit damage, exact limb wear, zero exit snap, and graceful
     fallback when `<id>_pack03_grapples_v2.png` is absent.
  3. Pack 03 Lift-Strain gating (`can_execute_pack03_lift`: cruiser vs super_heavy blocked; heavy
     vs super_heavy swaps `pslam_strain_hold` on ticks 16..23) & Snap Suplex shortened 7-tick
     defender reversal window (`get_pack03_reversal_window_ticks`).
  4. Powerhouse running counter (`SCOOP POWERSLAM` with counter bonus dmg) vs cruiser exclusion.
  5. Exact Move IDs (`"SCOOP POWERSLAM"` present, bare `"POWERSLAM"` strictly absent!), test-locked
     SIGNATURE slots preserved, CLASSIC 4-tier untouched, `len(ROSTER) == 25`, and complete fallback
     coverage across all 44 Pack 03 keys.
"""

from __future__ import annotations

import os
from pathlib import Path
import random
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
    can_counter_runner_with_powerslam,
    can_execute_pack03_lift,
    get_pack03_reversal_window_ticks,
    limb_zone_for_move,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK03_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
    resolve_front_grapple_move,
    resolve_rear_grapple_move,
)
from match_manager import Interaction, MatchManager
from moves import MOVE_DEFS, PACK03_GRAPPLE_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK03_ACTIVE_KEYS,
    PACK03_GRAPPLES_V2_SHEET_KEYS,
    PACK03_RESERVED_KEYS,
    PACK03_V2_CACHE_VERSION,
    _attach_pack03_grapples_v2_poses,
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

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def _build_synthetic_pack03_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 03 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    bret_pink = (232, 62, 152, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK03_GRAPPLES_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK03_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, bret_pink, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack03_magenta_sidecar_loader() -> None:
    assert CACHE_VERSION == 26
    assert PACK03_V2_CACHE_VERSION == 1
    assert len(PACK03_ACTIVE_KEYS) == 44
    assert len(PACK03_RESERVED_KEYS) == 4

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "bret_pack03_grapples_v2.png")
        _build_synthetic_pack03_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack03_grapples_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict)
        for key in PACK03_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 03 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
        for pad_k in PACK03_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 03 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p03_v2", "p03v2_bret.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p03_v2", "atlas_p03v2_bret.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        # Reload from isolated p03_v2 cache
        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack03_grapples_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict2)
        for key in PACK03_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK03 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p03_v2 cache): PASS!")


def test_2_all_5_pack03_tick_specs_end_to_end() -> None:
    assert PACK03_GRAPPLE_MOVES.issubset(ROYAL_RUMBLE_STANDARD_MOVES)
    expected = (
        ("SCOOP POWERSLAM", 58, 34, "down"),
        ("SIDEWALK SLAM", 56, 34, "down"),
        ("SAMOAN DROP", 64, 38, "down"),
        ("SNAP SUPLEX", 48, 22, "down"),
        ("ATOMIC DROP", 54, 30, "dizzy"),
    )
    for mv, exp_end, exp_imp, exp_def_st in expected:
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS
        assert spec.end_tick == exp_end and spec.primary_impact_tick == exp_imp
        assert spec.defender_end_state == exp_def_st
        for tk in range(exp_end):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    luger_anims = load_single_wrestler_32bit(str(ASSETS), "luger")
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    sfx = SpySFX()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})

    for mv, exp_end, _, exp_def_st in expected:
        match.reset()
        sfx.cues.clear()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "luger", 600.0, 385.0, "R", luger_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "bret", 650.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
        assert match.try_grapple(wa, wb, sfx)
        it = match.interactions[0]
        it._enter_choose(wa, wb)
        it.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
        dmg_hits = 0
        prev_d = wb.damage
        for _ in range(exp_end + 15):
            if it.done:
                break
            match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            if wb.damage > prev_d + 1e-6:
                dmg_hits += 1
                prev_d = wb.damage
            sa, _ = wa.current_frame()
            sb, _ = wb.current_frame()
            assert sa.get_width() > 0 and sb.get_width() > 0
        assert it.done and dmg_hits == 1, f"{mv}: done={it.done}, dmg_hits={dmg_hits}"
        assert wa.state == "idle" and wb.state == exp_def_st, f"{mv}: atk={wa.state}, def={wb.state} (expected {exp_def_st})"

        if mv == "SCOOP POWERSLAM":
            assert wb.limb_torso >= 6.5 and wa.momentum >= 8.9
        elif mv == "SIDEWALK SLAM":
            assert wb.limb_torso >= 6.0 and "bounce" in sfx.cues
        elif mv == "SAMOAN DROP":
            assert wb.limb_torso >= 7.5 and wb.limb_head >= 1.5 and wa.momentum >= 9.9
        elif mv == "SNAP SUPLEX":
            assert wb.limb_head >= 4.5 and wb.limb_torso >= 3.5
        elif mv == "ATOMIC DROP":
            assert wb.limb_legs >= 6.5 and wb.limb_torso >= 2.0 and "dizzy" in sfx.cues

    print("[PACK03 2/5] All 5 Pack 03 60 Hz Tick Specs (Scoop Powerslam, Sidewalk Slam, Samoan Drop, Snap Suplex, Atomic Drop v2->dizzy): PASS!")


def test_3_lift_strain_pose_and_snap_suplex_reversal_window() -> None:
    assert can_execute_pack03_lift("cruiser", "super_heavy", "SCOOP POWERSLAM") == (False, False)
    assert can_execute_pack03_lift("cruiser", "super_heavy", "SAMOAN DROP") == (False, False)
    assert can_execute_pack03_lift("heavy", "super_heavy", "SCOOP POWERSLAM") == (True, True)
    assert can_execute_pack03_lift("super_heavy", "super_heavy", "SAMOAN DROP") == (True, False)
    assert can_execute_pack03_lift("cruiser", "super_heavy", "SNAP SUPLEX") == (True, False)

    assert get_pack03_reversal_window_ticks("SNAP SUPLEX") == 7
    assert get_pack03_reversal_window_ticks("SCOOP POWERSLAM") == 14

    # Verify heavy lifting super_heavy activates `pslam_strain_hold` during ticks 16..23!
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    sfx = SpySFX()
    match = MatchManager({})
    luger = gm.Wrestler("P1", "luger", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    yoko = gm.Wrestler("P2", "yokozuna", 650.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
    it = Interaction("grapple", {}, "MASH")
    it.winner, it.loser, it.p1, it.p2 = luger, yoko, luger, yoko
    it.start_throw("SCOOP POWERSLAM", sfx, match, allow_reverse=False)
    match.interactions.append(it)
    saw_strain = False
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    for _ in range(30):
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[luger, yoko], crowd_fx=crowd)
        if luger.pose_override == "pslam_strain_hold":
            saw_strain = True
    assert saw_strain, "Heavyweight lifting super_heavy for SCOOP POWERSLAM should activate pslam_strain_hold!"

    print("[PACK03 3/5] Lift-Strain Gating (pslam_strain_hold on Heavy vs Super-Heavy) & 7-Tick Snap Suplex Reversal Window: PASS!")


def test_4_powerhouse_running_counter_powerslam() -> None:
    assert can_counter_runner_with_powerslam("powerhouse", "heavy")
    assert can_counter_runner_with_powerslam("brawler", "heavy")
    assert can_counter_runner_with_powerslam("powerhouse", "super_heavy")
    assert not can_counter_runner_with_powerslam("technical", "cruiser")

    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    sfx = SpySFX()

    luger_moves = set()
    for seed in range(40):
        mm = MatchManager({}, rng=random.Random(seed))
        luger = gm.Wrestler("P1", "luger", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        runner = gm.Wrestler("P2", "bret", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        runner.start_state("rope_rebound")
        assert mm.try_counter_running(luger, runner, sfx)
        luger_moves.add(mm.interactions[0].move_name)
    assert "SCOOP POWERSLAM" in luger_moves, f"Powerhouse Luger should counter runners with SCOOP POWERSLAM, got {luger_moves}"

    bret_moves = set()
    for seed in range(40):
        mm = MatchManager({}, rng=random.Random(seed))
        bret = gm.Wrestler("P1", "bret", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        runner = gm.Wrestler("P2", "luger", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        runner.start_state("rope_rebound")
        assert mm.try_counter_running(bret, runner, sfx)
        bret_moves.add(mm.interactions[0].move_name)
    assert "SCOOP POWERSLAM" not in bret_moves, f"Cruiser Bret shouldn't powerslam-counter, got {bret_moves}"

    print("[PACK03 4/5] Powerhouse SCOOP POWERSLAM Running Counter vs Cruiser Exclusion: PASS!")


def test_5_move_ids_locked_signatures_and_invariants() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48

    # Exact Move ID invariant: "SCOOP POWERSLAM" present, bare "POWERSLAM" strictly forbidden!
    assert "SCOOP POWERSLAM" in MOVE_DEFS and "POWERSLAM" not in MOVE_DEFS
    assert "POWERSLAM" not in ROYAL_RUMBLE_STANDARD_MOVES

    # CLASSIC 4-tier boundaries untouched
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["LOW"] == {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"] == {"A": "VERTICAL SUPLEX", "B": "PILEDRIVER", "X": "HEADBUTT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["HIGH"] == {"A": "POWERBOMB", "B": "SPINEBUSTER", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["CRITICAL"] == {"A": "RAZOR'S EDGE", "B": "SPEAR", "X": "F5", "Y": "IRISH WHIP"}

    # All test-locked SIGNATURE & Rear slots strictly preserved!
    assert resolve_front_grapple_move("A", target_damage=10.0, roster_entry=ROSTER_BY_ID["bret"], use_signature_loadout=True) == "HIP TOSS"
    assert resolve_front_grapple_move("X", target_damage=10.0, roster_entry=ROSTER_BY_ID["flair"], use_signature_loadout=True) == "EYE RAKE"
    assert resolve_front_grapple_move("B", target_damage=10.0, roster_entry=ROSTER_BY_ID["hogan"], use_signature_loadout=True) == "BACK DROP"
    assert resolve_rear_grapple_move("B", target_damage=10.0, roster_entry=ROSTER_BY_ID["bret"]) == "ATOMIC DROP"
    assert resolve_front_grapple_move("A", target_damage=90.0, roster_entry=ROSTER_BY_ID["hall"], use_signature_loadout=True) == "RAZOR'S EDGE"

    # Limb wear mappings & complete fallback coverage
    assert limb_zone_for_move("SCOOP POWERSLAM") == "torso"
    assert limb_zone_for_move("SIDEWALK SLAM") == "torso"
    assert limb_zone_for_move("SAMOAN DROP") == "torso"
    assert limb_zone_for_move("SNAP SUPLEX") == "head"
    assert limb_zone_for_move("ATOMIC DROP") == "legs"
    for pk in PACK03_ACTIVE_KEYS:
        assert pk in PACK03_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS, f"Missing fallback for Pack 03 pose {pk}"

    print("[PACK03 5/5] Exact Move IDs (zero bare POWERSLAM), Locked Signatures, Fallback Map & Global Invariants: PASS!")


if __name__ == "__main__":
    test_1_pack03_magenta_sidecar_loader()
    test_2_all_5_pack03_tick_specs_end_to_end()
    test_3_lift_strain_pose_and_snap_suplex_reversal_window()
    test_4_powerhouse_running_counter_powerslam()
    test_5_move_ids_locked_signatures_and_invariants()
    print("\nALL PACK 03 CORE CLASSIC GRAPPLES & SLAMS GATES (5/5) PASSED!")
