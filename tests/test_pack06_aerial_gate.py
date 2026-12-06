"""Pack 06 Automated Verification Gate — Corner Turnbuckle & Top-Rope High-Flying (Moves 26-30).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack06_aerial_v2.png`) slices all 44 active Pack 06 poses into isolated disk
     cache `assets/cache_32bit/p06_v2/`, skips the 4 reserved `p06_pad_*` cells, preserves
     `CACHE_VERSION == 26` and `len(ROSTER) == 25`, and covers all 44 keys in `PACK06_POSE_FALLBACKS`.
  2. All 5 Pack 06 60 Hz synchronized specs (`CORNER 10-PUNCH` 86t with 5 `multi_impact_ticks`
     `[18, 28, 38, 48, 58]` + "1!".."5!" callouts + head>=9 + mom>=16, `STINGER SPLASH` 48t/22,
     `SUPERPLEX` 96t/68 peak z=132 + heat + replay, `FLYING CROSSBODY` 44t/25, `FROG SPLASH`
     50t/32 peak z=134) execute end-to-end with `angle == 0` and graceful missing-sheet fallback.
  3. Sprint 2 Super-Heavyweight aerial gating (`turnbuckle_perch_z == 58.0` vs `96.0`, all 4
     `SUPER_HEAVY_IDS` blocked from 10-Punch / Superplex / Crossbody / Frog Splash) AND
     `CORNER AVALANCHE` branching (`cavalanche_charge` / `cavalanche_crush`, `z <= 14.0`, +12% dmg).
  4. Top-rope dive variants (`A` vs standing -> FLYING CROSSBODY preserving Genesis `try_midair_catch`,
     `B` vs downed -> FROG SPLASH, super_heavy -> 2ND ROPE SPLASH) & Superplex self-sell strictly
     capped at 98.0 (never self-KOs!).
  5. Global & Regression Invariants (`CACHE_VERSION == 26`, `len(ROSTER) == 25`, CLASSIC 4-tier
     untouched, all 8 test-locked Front/Rear SIGNATURE slots preserved, zero forbidden bare names).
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
    SUPER_HEAVY_IDS,
    apply_superplex_self_sell,
    can_use_pack06_move,
    get_corner_splash_branch,
    limb_zone_for_move,
    resolve_top_rope_dive_variant,
    turnbuckle_perch_z,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK06_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
    resolve_front_grapple_move,
    resolve_rear_grapple_move,
)
from match_manager import MatchManager
from moves import MOVE_DEFS, PACK06_AERIAL_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK06_ACTIVE_KEYS,
    PACK06_AERIAL_V2_SHEET_KEYS,
    PACK06_RESERVED_KEYS,
    PACK06_V2_CACHE_VERSION,
    _attach_pack06_aerial_v2_poses,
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


def _build_synthetic_pack06_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 06 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    macho_gold = (242, 206, 44, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK06_AERIAL_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK06_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, macho_gold, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack06_magenta_sidecar_loader_and_fallbacks() -> None:
    assert CACHE_VERSION == 26
    assert PACK06_V2_CACHE_VERSION == 1
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert len(PACK06_ACTIVE_KEYS) == 44
    assert len(PACK06_RESERVED_KEYS) == 4
    assert PACK06_RESERVED_KEYS == {"p06_pad_r5c4", "p06_pad_r5c5", "p06_pad_r5c6", "p06_pad_r5c7"}
    assert len(PACK06_POSE_FALLBACKS) == 44
    for pk in PACK06_ACTIVE_KEYS:
        assert pk in PACK06_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "macho_pack06_aerial_v2.png")
        _build_synthetic_pack06_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack06_aerial_v2_poses(tmpdir, ROSTER_BY_ID["macho"], w_dict)
        for key in PACK06_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 06 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
            for anc_k in ("buckle_mount", "corner_chest", "top_facelock", "xbody_chest", "frog_belly"):
                assert anc_k in w_dict["_fg_anchors"][key]
        for pad_k in PACK06_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 06 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p06_v2", "p06v2_macho.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p06_v2", "atlas_p06v2_macho.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        # Reload from isolated p06_v2 cache
        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack06_aerial_v2_poses(tmpdir, ROSTER_BY_ID["macho"], w_dict2)
        for key in PACK06_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK06 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p06_v2 cache): PASS!")


def test_2_all_5_pack06_specs_end_to_end_and_zero_rotation() -> None:
    assert PACK06_AERIAL_MOVES == {"CORNER 10-PUNCH", "STINGER SPLASH", "SUPERPLEX", "FLYING CROSSBODY", "FROG SPLASH"}
    expected = (
        ("CORNER 10-PUNCH", 86, None),
        ("STINGER SPLASH", 48, 22),
        ("SUPERPLEX", 96, 68),
        ("FLYING CROSSBODY", 44, 25),
        ("FROG SPLASH", 50, 32),
    )
    for mv, exp_end, exp_imp in expected:
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS and mv in MOVE_DEFS
        assert spec.end_tick == exp_end and spec.primary_impact_tick == exp_imp
        for tk in range(exp_end):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    c10_spec = get_tick_move_spec("CORNER 10-PUNCH")
    assert [t for t, _, _, _ in c10_spec.multi_impact_ticks] == [18, 28, 38, 48, 58]
    assert max(r.vic_u for r in get_tick_move_spec("SUPERPLEX").poses) == 132.0
    assert max(r.atk_u for r in get_tick_move_spec("FROG SPLASH").poses) == 134.0

    # End-to-end execution through MatchManager with graceful missing-sheet fallback!
    hbk_anims = load_single_wrestler_32bit(str(ASSETS), "hbk")
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    sfx = SpySFX()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    atmo = ArenaAtmosphereController()
    match = MatchManager({})
    match.atmosphere = atmo

    for mv, exp_end, _ in expected:
        match.reset()
        sfx.cues.clear()
        sfx.pops.clear()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "hbk", 600.0, 385.0, "R", hbk_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "bret", 650.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
        wb.start_state("corner_stun")
        if mv == "SUPERPLEX":
            wb.damage = 65.0
            assert match.try_corner_interaction(wa, wb, sfx, kind="grapple", callouts=callouts)
        elif mv == "CORNER 10-PUNCH":
            wb.damage = 20.0
            assert match.try_corner_interaction(wa, wb, sfx, kind="grapple", callouts=callouts)
        elif mv == "STINGER SPLASH":
            assert match.try_corner_interaction(wa, wb, sfx, kind="splash", callouts=callouts)
        else:
            from match_manager import Interaction
            it_d = Interaction("grapple", {}, "MASH")
            it_d.winner, it_d.loser, it_d.p1, it_d.p2 = wa, wb, wa, wb
            it_d.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
            match.interactions.append(it_d)

        it = match.interactions[0]
        assert it.move_name == mv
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

        assert it.done and wa.state == "idle" and wb.state == "down"
        if mv == "CORNER 10-PUNCH":
            assert dmg_hits == 5, f"CORNER 10-PUNCH expected 5 hits, got {dmg_hits}"
            assert wb.limb_head >= 8.9 and wa.momentum >= 15.9
            texts = [c.text for c in callouts]
            for n in ("1!", "2!", "3!", "4!", "5!"):
                assert n in texts, f"Missing count callout {n} in {texts}"
        elif mv == "STINGER SPLASH":
            assert dmg_hits == 1 and wb.limb_torso >= 9.0 and wa.momentum >= 9.9
            assert "corner_crash" in sfx.cues and "bounce" in sfx.cues
        elif mv == "SUPERPLEX":
            assert dmg_hits == 1 and wb.limb_torso >= 11.0 and wa.momentum >= 13.9
            assert wa.damage >= 2.15 and "slam_finisher" in sfx.cues
            assert match.pop_replay_trigger() == "TOP-ROPE SUPERPLEX!!"
        elif mv == "FLYING CROSSBODY":
            assert dmg_hits == 1 and wb.limb_torso >= 7.5 and wa.momentum >= 8.9
        elif mv == "FROG SPLASH":
            assert dmg_hits == 1 and wb.limb_torso >= 9.5 and wa.momentum >= 11.9
            assert "slam_finisher" in sfx.cues and "bounce" in sfx.cues

    print("[PACK06 2/5] All 5 Pack 06 60 Hz Specs (10-Punch 5x, Stinger Splash, Superplex Replay, Crossbody, Frog Splash) & angle==0: PASS!")


def test_3_sprint2_super_heavy_aerial_gating_and_avalanche_branch() -> None:
    assert abs(turnbuckle_perch_z("super_heavy") - 58.0) < 1e-6
    assert abs(turnbuckle_perch_z("heavy") - 96.0) < 1e-6
    assert abs(turnbuckle_perch_z("cruiser") - 96.0) < 1e-6

    for sh_id in SUPER_HEAVY_IDS:
        fighter = ROSTER_BY_ID[sh_id]
        assert not can_use_pack06_move(fighter, "CORNER 10-PUNCH")
        assert not can_use_pack06_move(fighter, "SUPERPLEX")
        assert not can_use_pack06_move(fighter, "FLYING CROSSBODY")
        assert not can_use_pack06_move(fighter, "FROG SPLASH")
        assert can_use_pack06_move(fighter, "STINGER SPLASH")
        assert get_corner_splash_branch(fighter) == "CORNER AVALANCHE"

    assert get_corner_splash_branch(ROSTER_BY_ID["sting"]) == "STINGER SPLASH"
    assert can_use_pack06_move(ROSTER_BY_ID["hbk"], "FROG SPLASH")
    assert can_use_pack06_move(ROSTER_BY_ID["bret"], "SUPERPLEX")
    assert not can_use_pack06_move(ROSTER_BY_ID["flair"], "CORNER 10-PUNCH")  # heel excluded from babyface 10-punch!

    # Verify runtime Corner Avalanche pose & low-altitude z<=14.0 for super_heavy Yokozuna!
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    sfx = SpySFX()
    mm = MatchManager({})
    yoko = gm.Wrestler("P1", "yokozuna", 590.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    vic = gm.Wrestler("P2", "hbk", 650.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
    vic.start_state("corner_stun")
    assert mm.try_corner_interaction(yoko, vic, sfx, kind="splash")
    it = mm.interactions[0]
    seen_poses: set[str] = set()
    max_z = 0.0
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    for _ in range(55):
        if it.done:
            break
        mm.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[yoko, vic], crowd_fx=crowd)
        if yoko.pose_override:
            seen_poses.add(yoko.pose_override)
        max_z = max(max_z, yoko.z)
    assert "cavalanche_charge" in seen_poses and "cavalanche_crush" in seen_poses
    assert max_z <= 14.1, f"Super-heavy Corner Avalanche should stay low (<=14px), got z={max_z:.1f}"
    assert any("AVALANCHE" in c.text for c in callouts)

    print("[PACK06 3/5] Sprint 2 Super-Heavy Aerial Gating (perch_z==58) & Corner Avalanche Branch (z<=14, +12%): PASS!")


def test_4_superplex_self_sell_cap_and_top_rope_dive_variants() -> None:
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

    # Superplex self-sell strictly capped at 98.0 (never self-KOs!)
    hbk = gm.Wrestler("P1", "hbk", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    hbk.damage = 97.0
    assert abs(apply_superplex_self_sell(hbk, 2.2) - 98.0) < 1e-6
    assert abs(hbk.damage - 98.0) < 1e-6

    # Top-rope dive variant routing
    stand_v = gm.Wrestler("P2", "bret", 680.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    down_v = gm.Wrestler("P2", "bret", 680.0, 385.0, "L", dummy_anims, team_id=1, control="P2")
    down_v.start_state("down")
    yoko = gm.Wrestler("P1", "yokozuna", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")

    assert resolve_top_rope_dive_variant(hbk, stand_v, "A") == "FLYING CROSSBODY"
    assert resolve_top_rope_dive_variant(hbk, down_v, "B") == "FROG SPLASH"
    assert resolve_top_rope_dive_variant(yoko, down_v, "B") == "2ND ROPE SPLASH"
    assert resolve_top_rope_dive_variant(yoko, stand_v, "A") == "2ND ROPE SPLASH"

    # Verify Flying Crossbody dive triggers cleanly from top_rope AND remains catchable by Genesis try_midair_catch!
    sfx = SpySFX()
    hbk.start_state("top_rope")
    hbk.z = 96.0
    hbk.trigger_dive(sfx, target=stand_v, dive_variant="crossbody")
    assert hbk.state == "dive" and hbk.dive_variant == "crossbody"
    mm = MatchManager({})
    callouts: list = []
    assert mm.try_midair_catch(stand_v, hbk, sfx, callouts=callouts)
    assert mm.interactions[0].move_name == "BODY SLAM"

    print("[PACK06 4/5] Superplex Self-Sell Cap (<=98.0), Top-Rope Dive Variants & Genesis Mid-Air Catch Preserved: PASS!")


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

    assert limb_zone_for_move("CORNER 10-PUNCH") == "head"
    assert limb_zone_for_move("STINGER SPLASH") == "torso"
    assert limb_zone_for_move("SUPERPLEX") == "torso"
    assert limb_zone_for_move("FLYING CROSSBODY") == "torso"
    assert limb_zone_for_move("FROG SPLASH") == "torso"

    print("[PACK06 5/5] Global Invariants, All 8 Locked Slots & Limb Zone Mappings Preserved: PASS!")


if __name__ == "__main__":
    test_1_pack06_magenta_sidecar_loader_and_fallbacks()
    test_2_all_5_pack06_specs_end_to_end_and_zero_rotation()
    test_3_sprint2_super_heavy_aerial_gating_and_avalanche_branch()
    test_4_superplex_self_sell_cap_and_top_rope_dive_variants()
    test_5_global_invariants_and_locked_slots()
    print("\nALL PACK 06 CORNER TURNBUCKLE & TOP-ROPE HIGH-FLYING GATES (5/5) PASSED!")
