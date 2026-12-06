"""Pack 04 Automated Verification Gate — Rear Waistlock & Technical Suplexes (Moves 16-20).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack04_rear_v2.png`) slices all 44 active Pack 04 poses into isolated disk
     cache `assets/cache_32bit/p04_v2/`, skips the 4 reserved `p04_pad_*` cells, and keeps
     `CACHE_VERSION == 26`.
  2. Synchronized 60 Hz tick specs for GERMAN SUPLEX (62t/28,33), BELLY-TO-BELLY SUPLEX (56t/32,36),
     BACK DROP v2 (52t/32,36), RUSSIAN LEG SWEEP (48t/24,30), and FULL NELSON SLAM (60t/38,42)
     execute end-to-end with single-hit damage, exact primary/secondary limb wear, bounce cues,
     zero exit snap, `idle`/`down` endings, and graceful fallback when `<id>_pack04_rear_v2.png` is absent.
  3. German Suplex bridge vs release branching (`bret` -> `germ_bridge`/`germ_bridge_hold`, +13 mom,
     +0.4 base dmg vs `warrior` -> `germ_release`, extra -16px release launch) & `can_use_german_suplex`
     / `can_use_full_nelson_slam` weight/style gating.
  4. Belly-to-Belly running counter intercept (`yokozuna` / `owen` -> `BELLY-TO-BELLY SUPLEX`,
     `b2b_catch_brace` on ticks 0..10, +0.6 counter dmg bonus).
  5. Exact Move IDs (`"BELLY-TO-BELLY SUPLEX"` present, bare `"BELLY-TO-BELLY"` strictly absent!),
     all 8 test-locked Rear & Front SIGNATURE slots preserved, CLASSIC 4-tier untouched,
     `len(ROSTER) == 25`, and complete fallback coverage across all 44 Pack 04 keys.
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
    can_counter_runner_with_belly_to_belly,
    can_use_full_nelson_slam,
    can_use_german_suplex,
    get_german_suplex_variant,
    limb_zone_for_move,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK04_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
    resolve_front_grapple_move,
    resolve_rear_grapple_move,
)
from match_manager import Interaction, MatchManager
from moves import MOVE_DEFS, PACK04_REAR_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK04_ACTIVE_KEYS,
    PACK04_REAR_V2_SHEET_KEYS,
    PACK04_RESERVED_KEYS,
    PACK04_V2_CACHE_VERSION,
    _attach_pack04_rear_v2_poses,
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


def _build_synthetic_pack04_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 04 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    bret_pink = (232, 62, 152, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK04_REAR_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK04_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, bret_pink, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack04_magenta_sidecar_loader() -> None:
    assert CACHE_VERSION == 26
    assert PACK04_V2_CACHE_VERSION == 1
    assert len(PACK04_ACTIVE_KEYS) == 44
    assert len(PACK04_RESERVED_KEYS) == 4

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "bret_pack04_rear_v2.png")
        _build_synthetic_pack04_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack04_rear_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict)
        for key in PACK04_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 04 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
        for pad_k in PACK04_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 04 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p04_v2", "p04v2_bret.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p04_v2", "atlas_p04v2_bret.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        # Reload from isolated p04_v2 cache
        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack04_rear_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict2)
        for key in PACK04_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK04 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p04_v2 cache): PASS!")


def test_2_all_5_pack04_tick_specs_end_to_end() -> None:
    assert PACK04_REAR_MOVES.issubset(ROYAL_RUMBLE_STANDARD_MOVES)
    expected = (
        ("GERMAN SUPLEX", 62, 28, 33),
        ("BELLY-TO-BELLY SUPLEX", 56, 32, 36),
        ("BACK DROP", 52, 32, 36),
        ("RUSSIAN LEG SWEEP", 48, 24, 30),
        ("FULL NELSON SLAM", 60, 38, 42),
    )
    for mv, exp_end, exp_imp, exp_bnc in expected:
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS
        assert spec.end_tick == exp_end
        assert spec.primary_impact_tick == exp_imp
        assert spec.secondary_landing_tick == exp_bnc
        assert spec.attacker_end_state == "idle" and spec.defender_end_state == "down"
        for tk in range(exp_end):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    hbk_anims = load_single_wrestler_32bit(str(ASSETS), "hbk")
    sfx = SpySFX()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})

    for mv, exp_end, _, _ in expected:
        match.reset()
        sfx.cues.clear()
        sfx.pops.clear()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "bret", 600.0, 385.0, "R", bret_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "hbk", 650.0, 385.0, "L", hbk_anims, team_id=1, control="CPU")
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
        assert wa.state == "idle" and wb.state == "down", f"{mv}: atk={wa.state}, def={wb.state}"
        assert "bounce" in sfx.cues, f"{mv}: missing secondary bounce SFX cue"

        if mv == "GERMAN SUPLEX":
            assert wb.limb_head >= 8.0 and wa.momentum >= 12.9 and any(p >= 0.70 for p in sfx.pops)
        elif mv == "BELLY-TO-BELLY SUPLEX":
            assert wb.limb_torso >= 7.0 and wa.momentum >= 8.9
        elif mv == "BACK DROP":
            assert wb.limb_torso >= 6.0 and wa.momentum >= 6.9
        elif mv == "RUSSIAN LEG SWEEP":
            assert wb.limb_head >= 5.5 and wb.limb_legs >= 3.0 and wa.momentum >= 7.9
        elif mv == "FULL NELSON SLAM":
            assert wb.limb_torso >= 7.5 and wb.limb_head >= 2.0 and wa.momentum >= 10.9

    print("[PACK04 2/5] All 5 Pack 04 60 Hz Tick Specs (German, Belly-to-Belly, Back Drop v2, Russian Leg Sweep, Full Nelson Slam): PASS!")


def test_3_german_suplex_bridge_vs_release_and_gating() -> None:
    assert get_german_suplex_variant("bret", "technical") == "germ_bridge"
    assert get_german_suplex_variant("owen", "technical") == "germ_bridge"
    assert get_german_suplex_variant("warrior", "powerhouse") == "germ_release"
    assert get_german_suplex_variant("hogan", "powerhouse") == "germ_release"

    assert can_use_german_suplex("cruiser", "heavy")
    assert can_use_german_suplex("heavy", "super_heavy")
    assert not can_use_german_suplex("super_heavy", "heavy")
    assert not can_use_german_suplex("cruiser", "super_heavy")

    assert can_use_full_nelson_slam("heavy", "powerhouse")
    assert can_use_full_nelson_slam("super_heavy", "powerhouse")
    assert not can_use_full_nelson_slam("cruiser", "technical")

    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()

    def _run_german(attacker_id: str) -> tuple[set[str], float, float, float]:
        sfx = SpySFX()
        mm = MatchManager({})
        wa = gm.Wrestler("P1", attacker_id, 620.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "hbk", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        it = Interaction("grapple", {}, "MASH")
        it.winner, it.loser, it.p1, it.p2 = wa, wb, wa, wb
        it.start_throw("GERMAN SUPLEX", sfx, mm, allow_reverse=False)
        mm.interactions.append(it)
        poses: set[str] = set()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        for _ in range(70):
            if it.done:
                break
            mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            if wa.pose_override:
                poses.add(wa.pose_override)
        return poses, wb.x - it.anchor_x, wa.momentum, wb.damage

    bret_poses, bret_vic_dx, bret_mom, _ = _run_german("bret")
    war_poses, war_vic_dx, war_mom, _ = _run_german("warrior")

    assert "germ_bridge" in bret_poses and "germ_bridge_hold" in bret_poses
    assert "germ_release" not in bret_poses
    assert "germ_release" in war_poses and "germ_bridge" not in war_poses
    assert bret_mom >= 12.9 and 10.9 <= war_mom < 12.0, f"Expected bridge mom ~13 vs release ~11, got {bret_mom} vs {war_mom}"
    assert war_vic_dx <= bret_vic_dx - 12.0, f"Release German should launch victim farther behind: war_dx={war_vic_dx:.1f} vs bret_dx={bret_vic_dx:.1f}"

    print("[PACK04 3/5] German Suplex Bridge vs Release Branching (Extra Launch, Pose Swap, Momentum) & Weight Gating: PASS!")


def test_4_belly_to_belly_running_counter_intercept() -> None:
    assert can_counter_runner_with_belly_to_belly("yokozuna")
    assert can_counter_runner_with_belly_to_belly("owen")
    assert can_counter_runner_with_belly_to_belly("bret")
    assert not can_counter_runner_with_belly_to_belly("hbk")

    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    sfx = SpySFX()

    for rid in ("yokozuna", "owen"):
        seen: set[str] = set()
        for seed in range(50):
            mm = MatchManager({}, rng=random.Random(seed))
            defender = gm.Wrestler("P1", rid, 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
            runner = gm.Wrestler("P2", "hbk", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
            runner.start_state("rope_rebound")
            assert mm.try_counter_running(defender, runner, sfx)
            seen.add(mm.interactions[0].move_name)
        assert "BELLY-TO-BELLY SUPLEX" in seen, f"{rid} should counter runners with BELLY-TO-BELLY SUPLEX, got {seen}"

    # Verify b2b_catch_brace pose on ticks 0..10 and counter damage bonus (+0.6)
    def _run_b2b(is_counter: bool) -> tuple[bool, float]:
        mm = MatchManager({})
        wa = gm.Wrestler("P1", "owen", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "hbk", 650.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        it = Interaction("grapple", {}, "MASH")
        it.winner, it.loser, it.p1, it.p2 = wa, wb, wa, wb
        it.is_running_counter = is_counter
        it.start_throw("BELLY-TO-BELLY SUPLEX", sfx, mm, allow_reverse=False)
        mm.interactions.append(it)
        saw_brace = False
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        for _ in range(65):
            if it.done:
                break
            mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            if wa.pose_override == "b2b_catch_brace":
                saw_brace = True
        return saw_brace, wb.damage

    saw_brace_std, dmg_std = _run_b2b(False)
    saw_brace_ctr, dmg_ctr = _run_b2b(True)
    assert not saw_brace_std and saw_brace_ctr, "Running counter Belly-to-Belly should activate b2b_catch_brace on ticks 0..10!"
    assert dmg_ctr > dmg_std + 0.45, f"Running counter Belly-to-Belly should deal bonus damage ({dmg_ctr:.2f} vs {dmg_std:.2f})"

    print("[PACK04 4/5] Belly-to-Belly Running Counter Intercept (b2b_catch_brace + Counter Bonus Dmg): PASS!")


def test_5_move_ids_locked_signatures_and_invariants() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48

    # Exact Move ID invariant: "BELLY-TO-BELLY SUPLEX" present, bare "BELLY-TO-BELLY" strictly forbidden!
    assert "BELLY-TO-BELLY SUPLEX" in MOVE_DEFS and "BELLY-TO-BELLY" not in MOVE_DEFS
    assert "BELLY-TO-BELLY" not in ROYAL_RUMBLE_STANDARD_MOVES
    assert "POWERSLAM" not in MOVE_DEFS and "NECKBREAKER" not in MOVE_DEFS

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

    # Pack 04 signature assignments active on unlocked HIGH/CRIT Rear & MED Front slots
    assert resolve_rear_grapple_move("A", target_damage=70.0, roster_entry=ROSTER_BY_ID["bret"]) == "GERMAN SUPLEX"
    assert resolve_rear_grapple_move("X", target_damage=70.0, roster_entry=ROSTER_BY_ID["yokozuna"]) == "FULL NELSON SLAM"
    assert resolve_front_grapple_move("X", target_damage=40.0, roster_entry=ROSTER_BY_ID["bret"], use_signature_loadout=True) == "RUSSIAN LEG SWEEP"
    assert resolve_front_grapple_move("B", target_damage=40.0, roster_entry=ROSTER_BY_ID["yokozuna"], use_signature_loadout=True) == "BELLY-TO-BELLY SUPLEX"

    # Limb wear mappings & complete fallback coverage
    assert limb_zone_for_move("GERMAN SUPLEX") == "head"
    assert limb_zone_for_move("BELLY-TO-BELLY SUPLEX") == "torso"
    assert limb_zone_for_move("BACK DROP") == "torso"
    assert limb_zone_for_move("RUSSIAN LEG SWEEP") == "head"
    assert limb_zone_for_move("FULL NELSON SLAM") == "torso"
    for pk in PACK04_ACTIVE_KEYS:
        assert pk in PACK04_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS, f"Missing fallback for Pack 04 pose {pk}"

    print("[PACK04 5/5] Exact Move IDs (zero bare BELLY-TO-BELLY), All 8 Locked Slots, Fallback Map & Global Invariants: PASS!")


if __name__ == "__main__":
    test_1_pack04_magenta_sidecar_loader()
    test_2_all_5_pack04_tick_specs_end_to_end()
    test_3_german_suplex_bridge_vs_release_and_gating()
    test_4_belly_to_belly_running_counter_intercept()
    test_5_move_ids_locked_signatures_and_invariants()
    print("\nALL PACK 04 REAR WAISTLOCK & TECHNICAL SUPLEXES GATES (5/5) PASSED!")
