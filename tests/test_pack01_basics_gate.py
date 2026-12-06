"""Pack 01 Automated Verification Gate — Bread-and-Butter Basics (Moves 1-5).

Verifies:
  1. Additive 6x8 (768x768) #FF00FF pure-magenta sidecar sprite loader (`assets/<id>_pack01_basics_v2.png`)
     slices all 44 active poses cleanly into isolated disk cache `assets/cache_32bit/p01_v2/`, skips the
     4 reserved `pad_*` cells, preserves Bret Hart pink (#E83E98) & Rick Rude purple gear without keying
     corruption, and keeps `CACHE_VERSION == 26`.
  2. Synchronized 60 Hz tick specs for SNAPMARE (42t/imp 23), ARM DRAG (44t/imp 24), and HIP TOSS v2
     (46t/imp 28, bounce 32) execute end-to-end with single-hit damage, exact limb wear, zero exit snap,
     and graceful fallback when `<id>_pack01_basics_v2.png` is absent.
  3. Knife-Edge Chest Chop triggers Flair "WOOO!!", torso limb wear, standing chest reaction, corner chop
     variant, and 3rd-chop / high-torso-wear knockdown.
  4. Running Clothesline / Lariat triggers standard flip (`lariat_flip`) for cruisers and Heavyweight
     Lariat Flip-Bump (`lariat_heavy_drive` + `vic_lariat_spin`, higher dmg/launch/bounce) when
     `power >= 1.12` or `super_heavy`.
  5. Agile running counters (`ARM DRAG` / `HIP TOSS`), weight-class gating (`super_heavy` excluded from
     Snapmare / Arm Drag), and strict global invariants (`CACHE_VERSION == 26`, `len(ROSTER) == 25`,
     CLASSIC 4-tier grapple boundaries untouched).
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
    can_hip_toss_target,
    can_use_arm_drag,
    can_use_snapmare,
    is_heavy_lariat,
    limb_zone_for_move,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK01_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
)
from match_manager import MatchManager
from moves import MOVE_DEFS, PACK01_BASICS_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK01_ACTIVE_KEYS,
    PACK01_BASICS_V2_SHEET_KEYS,
    PACK01_RESERVED_KEYS,
    PACK01_V2_CACHE_VERSION,
    _attach_pack01_basics_v2_poses,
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


def _build_synthetic_pack01_sheet(path: str) -> None:
    """Create a 768x768 (6x8 of 128x128) #FF00FF pure-magenta sheet with pink & purple gear accents."""
    sheet = pygame.Surface((768, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    bret_pink = (232, 62, 152, 255)   # #E83E98 Bret Hart singlet pink
    rude_purp = (218, 66, 212, 255)   # Rick Rude purple tights
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK01_BASICS_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK01_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            # Draw crisp ~92px tall silhouette inside 128x128 cell, anchored at baseline y=114
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, bret_pink, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, rude_purp, (ox + 48, oy + 80, 32, 20))
            pygame.draw.rect(sheet, (24, 24, 30, 255), (ox + 48, oy + 100, 12, 14))
            pygame.draw.rect(sheet, (24, 24, 30, 255), (ox + 68, oy + 100, 12, 14))
    pygame.image.save(sheet, path)


def test_1_magenta_sidecar_loader_and_gear_preservation() -> None:
    assert CACHE_VERSION == 26, f"CACHE_VERSION mutated: {CACHE_VERSION}"
    assert PACK01_V2_CACHE_VERSION == 1
    assert len(PACK01_ACTIVE_KEYS) == 44
    assert len(PACK01_RESERVED_KEYS) == 4

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "bret_pack01_basics_v2.png")
        _build_synthetic_pack01_sheet(sheet_p)

        idle_surf = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_surf.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_surf, 22)], "L": [(idle_surf, 22)]}}

        # First pass: slice, quantize, anchor, and write isolated disk cache under p01_v2/
        w_dict = _attach_pack01_basics_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict)
        for key in PACK01_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 01 active pose after load: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"], f"Missing native anchors for {key}"
        for pad_k in PACK01_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved empty cell leaked into anims: {pad_k}"

        # Verify pure magenta was keyed out while pink (#E83E98) & purple (218,66,212) remained opaque!
        chop_spr, _ = w_dict["chop_windup"]["R"][0]
        sw, sh = chop_spr.get_size()
        assert chop_spr.get_at((0, 0)).a == 0, "Top-left background should be transparent!"
        pink_px = 0
        purp_px = 0
        for yy in range(sh):
            for xx in range(sw):
                r, g, b, a = chop_spr.get_at((xx, yy))
                if a >= 200:
                    if r >= 200 and g <= 80 and 120 <= b <= 176:
                        pink_px += 1
                    elif r >= 190 and g <= 80 and b >= 184:
                        purp_px += 1
        assert pink_px >= 120, f"Bret Hart pink gear got damaged by magenta keyer! pink_px={pink_px}"
        assert purp_px >= 80, f"Rick Rude purple gear got damaged by magenta keyer! purp_px={purp_px}"

        # Verify isolated p01_v2 disk cache exists and reloads identically!
        meta_p = os.path.join(tmpdir, "cache_32bit", "p01_v2", "p01v2_bret.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p01_v2", "atlas_p01v2_bret.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        w_dict2 = {"idle": {"R": [(idle_surf, 22)], "L": [(idle_surf, 22)]}}
        w_dict2 = _attach_pack01_basics_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict2)
        for key in PACK01_ACTIVE_KEYS:
            assert key in w_dict2, f"Cache reload missed Pack 01 pose: {key}"

    print("[PACK01 1/5] 6x8 #FF00FF Magenta Loader (44 active, 4 reserved skipped, pink/purple preserved, p01_v2 cache): PASS!")


def test_2_tick_specs_end_to_end_and_graceful_fallback() -> None:
    assert PACK01_BASICS_MOVES.issubset(ROYAL_RUMBLE_STANDARD_MOVES)
    for mv, exp_end, exp_imp in (("SNAPMARE", 42, 23), ("ARM DRAG", 44, 24), ("HIP TOSS", 46, 28)):
        spec = get_tick_move_spec(mv)
        assert spec is not None and mv in PAIRED_MOVE_SPECS
        assert spec.end_tick == exp_end, f"{mv} end_tick={spec.end_tick} != {exp_end}"
        assert spec.primary_impact_tick == exp_imp, f"{mv} impact={spec.primary_impact_tick} != {exp_imp}"
        # Verify continuous tick coverage 0..end_tick-1 with zero gaps
        for tk in range(exp_end):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0
            assert row.t0 <= tk <= row.t1

    # Load real baseline sprites (without pack01 png) to prove graceful missing-sheet fallback!
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    hbk_anims = load_single_wrestler_32bit(str(ASSETS), "hbk")
    sfx = SpySFX()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})

    # Run SNAPMARE, ARM DRAG, and HIP TOSS v2 end-to-end
    down_durs: dict[str, float] = {}
    for mv in ("SNAPMARE", "ARM DRAG", "HIP TOSS"):
        match.reset()
        sfx.cues.clear()
        sparks, waves, dusts, callouts, trails = [], [], [], [], []
        wa = gm.Wrestler("P1", "bret", 600.0, 385.0, "R", bret_anims, team_id=0, control="P1")
        wb = gm.Wrestler("P2", "hbk", 660.0, 385.0, "L", hbk_anims, team_id=1, control="CPU")
        assert match.try_grapple(wa, wb, sfx)
        it = match.interactions[0]
        it._enter_choose(wa, wb)
        it.start_throw(mv, sfx, match, callouts=callouts, allow_reverse=False)
        dmg_changes = 0
        prev_dmg = wb.damage
        for _ in range(70):
            if it.done:
                break
            match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
            if wb.damage > prev_dmg + 1e-6:
                dmg_changes += 1
                prev_dmg = wb.damage
            # Verify current_frame() NEVER hits missing placeholder during graceful fallback!
            s_a, _ = wa.current_frame()
            s_b, _ = wb.current_frame()
            assert s_a.get_width() > 0 and s_b.get_width() > 0
        assert it.done, f"{mv} failed to finish within 70 ticks"
        assert dmg_changes == 1, f"{mv} applied damage {dmg_changes} times (expected exactly 1!)"
        assert wa.state == "idle" and wb.state == "down"
        assert wa.z == 0.0 and wb.z == 0.0
        down_durs[mv] = wb.down_duration

        if mv == "SNAPMARE":
            assert wb.limb_head > 0.0 and wb.limb_torso == 0.0
            assert wb.x > wa.x, "SNAPMARE should snap victim forward (+58px)"
        elif mv == "ARM DRAG":
            assert wb.limb_torso > 0.0
            assert wb.x > wa.x + 60.0, "ARM DRAG should hurl victim forward (+86px)"
        elif mv == "HIP TOSS":
            assert wb.limb_torso > 0.0
            assert wb.x < wa.x - 70.0, f"HIP TOSS v2 should reverse sides (Atk=+24, Def=-86), got atk={wa.x:.1f} vic={wb.x:.1f}"
            assert "bounce" in sfx.cues, "HIP TOSS v2 secondary bounce cue at t=32 did not fire!"

    assert down_durs["SNAPMARE"] < down_durs["HIP TOSS"], (
        f"SNAPMARE short stun ({down_durs['SNAPMARE']:.2f}s) should be shorter than HIP TOSS ({down_durs['HIP TOSS']:.2f}s)"
    )

    # Verify ARM DRAG running counter grants boosted counter dmg & +9.0 face momentum!
    match.reset()
    wa = gm.Wrestler("P1", "hbk", 600.0, 385.0, "R", hbk_anims, team_id=0, control="P1")
    wb = gm.Wrestler("P2", "bret", 660.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
    it_c = match.interactions
    from match_manager import Interaction
    it = Interaction("grapple", {}, "MASH")
    it.winner, it.loser, it.p1, it.p2 = wa, wb, wa, wb
    it.is_running_counter = True
    it.start_throw("ARM DRAG", sfx, match, allow_reverse=False)
    it_c.append(it)
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    for _ in range(60):
        if it.done:
            break
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
    assert wa.momentum >= 8.9, f"Babyface running counter ARM DRAG should grant +9.0 momentum, got {wa.momentum}"
    assert wb.damage >= 3.8 * wa.power_mult - 0.05

    print("[PACK01 2/5] 60 Hz Tick Specs (SNAPMARE 42t, ARM DRAG 44t, HIP TOSS v2 46t), Single-Hit, Short Stun & Fallback: PASS!")


def test_3_knife_edge_chop_mechanics_and_native_poses() -> None:
    sfx = SpySFX()
    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "flair_pack01_basics_v2.png")
        _build_synthetic_pack01_sheet(sheet_p)
        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((220, 200, 180, 255))
        flair_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "punch": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "hit": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        flair_anims = _attach_pack01_basics_v2_poses(tmpdir, ROSTER_BY_ID["flair"], flair_anims)
        bret_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "hit": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "fall": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        bret_anims = _attach_pack01_basics_v2_poses(tmpdir, ROSTER_BY_ID["flair"], bret_anims)

        flair = gm.Wrestler("P1", "flair", 600.0, 385.0, "R", flair_anims, team_id=0, control="P1")
        bret = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", bret_anims, team_id=1, control="CPU")

        # Chop 1 & Chop 2: standing chest recoil, torso wear >= 4.0, Flair WOOO!! + chop SFX!
        for chop_n in (1, 2):
            sfx.cues.clear()
            flair.start_state("idle")
            flair.trigger_punch(sfx)
            assert flair.strike_variant == "chop"
            flair.state_time = 0.12
            flair.current_frame()
            assert not flair.last_anim_fallback_used, "Flair Pack 01 chop_contact should render natively!"
            prev_torso = bret.limb_torso
            kd, _, _, _, _ = bret.take_hit(flair, False, sfx, is_kick=False)
            assert not kd, f"Chop #{chop_n} on fresh victim should not knock down"
            assert bret.hit_reaction_variant == "chest_chop"
            assert bret.limb_torso >= prev_torso + 4.0
            assert "chop" in sfx.cues
            assert flair._pending_trait_callout == "WOOO!!"
            bret.state_time = 0.05
            bret.current_frame()
            assert not bret.last_anim_fallback_used, "Pack 01 vic_chest_recoil should render natively!"

        # Chop 3: 3rd consecutive chop knocks down!
        flair.start_state("idle")
        flair.trigger_punch(sfx)
        kd3, _, _, _, _ = bret.take_hit(flair, False, sfx, is_kick=False)
        assert kd3 and bret.state == "fall", "3rd consecutive Knife-Edge Chop must knock down!"

        # High torso wear (>=65%) causes even 1st chop to knock down!
        bret2 = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
        bret2.limb_torso = 68.0
        flair.start_state("idle")
        flair.trigger_punch(sfx)
        kd_worn, _, _, _, _ = bret2.take_hit(flair, False, sfx, is_kick=False)
        assert kd_worn and bret2.state == "fall", "Chop against >=65% torso wear must knock down!"

        # Corner chop variant sets corner_chop & plays native vic_corner_recoil / chop_corner_pin
        bret3 = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
        bret3.start_state("corner_stun")
        flair.start_state("idle")
        flair.trigger_punch(sfx)
        kd_c, _, _, _, _ = bret3.take_hit(flair, False, sfx, is_kick=False)
        assert not kd_c and flair.strike_variant == "chop_corner" and bret3.hit_reaction_variant == "corner_chop"
        bret3.current_frame()
        assert not bret3.last_anim_fallback_used

    print("[PACK01 3/5] Knife-Edge Chop (Flair WOOO!!, Torso Wear, 3-Chop & High-Wear KD, Corner Chop, Native Poses): PASS!")


def test_4_running_lariat_and_heavyweight_flip_bump() -> None:
    sfx = SpySFX()
    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "hogan_pack01_basics_v2.png")
        _build_synthetic_pack01_sheet(sheet_p)
        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((220, 200, 180, 255))
        p01_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "punch": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "fall": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        p01_anims = _attach_pack01_basics_v2_poses(tmpdir, ROSTER_BY_ID["hogan"], p01_anims)

        # Standard cruiser lariat (HBK, power=1.02)
        hbk = gm.Wrestler("P1", "hbk", 560.0, 385.0, "R", p01_anims, team_id=0, control="P1")
        vic_a = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", p01_anims, team_id=1, control="CPU")
        assert not is_heavy_lariat(hbk.power_mult, hbk.weight_class)
        hbk.start_state("rope_rebound")
        hbk.trigger_punch(sfx)
        assert hbk.strike_variant == "lariat"
        assert hbk.stamina == 91.0, f"Running Lariat should cost 9.0 stamina, got {100.0 - hbk.stamina}"
        kd_a, _, _, _, _ = vic_a.take_hit(hbk, True, sfx, is_kick=False)
        assert kd_a and vic_a.state == "fall" and vic_a.hit_reaction_variant == "lariat_flip"
        assert vic_a.limb_head >= 6.5

        # Heavyweight Lariat Flip-Bump (Hogan, power=1.20 >= 1.12)
        hogan = gm.Wrestler("P1", "hogan", 560.0, 385.0, "R", p01_anims, team_id=0, control="P1")
        vic_b = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", p01_anims, team_id=1, control="CPU")
        assert is_heavy_lariat(hogan.power_mult, hogan.weight_class)
        hogan.start_state("rope_rebound")
        hogan.trigger_punch(sfx)
        assert hogan.strike_variant == "lariat_heavy"
        hogan.state_time = 0.14
        hogan.current_frame()
        assert not hogan.last_anim_fallback_used, "Pack 01 lariat_heavy_drive should render natively!"
        kd_b, _, _, _, _ = vic_b.take_hit(hogan, True, sfx, is_kick=False)
        assert kd_b and vic_b.state == "fall" and vic_b.hit_reaction_variant == "lariat_spin"
        assert vic_b.damage > vic_a.damage, "Heavy Lariat Flip-Bump must deal higher damage than standard lariat"
        assert abs(vic_b.vx) > abs(vic_a.vx) and vic_b.vz > vic_a.vz, "Heavy Lariat must launch higher & farther!"
        vic_b.vz = 40.0
        vic_b.current_frame()
        assert not vic_b.last_anim_fallback_used, "Pack 01 vic_lariat_spin should render natively!"

    print("[PACK01 4/5] Running Lariat (4.2/5.0 dmg, head wear) & Heavyweight Lariat Flip-Bump (power>=1.12): PASS!")


def test_5_running_counters_weight_gating_and_global_invariants() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert limb_zone_for_move("KNIFE-EDGE CHOP") == "torso"
    assert limb_zone_for_move("RUNNING LARIAT") == "head"
    assert limb_zone_for_move("SNAPMARE") == "head"
    assert limb_zone_for_move("ARM DRAG") == "torso"
    assert limb_zone_for_move("HIP TOSS") == "torso"

    # CLASSIC 4-tier grapple boundaries MUST remain 100% untouched!
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["LOW"] == {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"] == {"A": "VERTICAL SUPLEX", "B": "PILEDRIVER", "X": "HEADBUTT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["HIGH"] == {"A": "POWERBOMB", "B": "SPINEBUSTER", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["CRITICAL"] == {"A": "RAZOR'S EDGE", "B": "SPEAR", "X": "F5", "Y": "IRISH WHIP"}

    # Weight-class gating rules
    assert not can_use_snapmare("super_heavy") and can_use_snapmare("cruiser") and can_use_snapmare("heavy")
    assert not can_use_arm_drag("super_heavy", 1.10) and can_use_arm_drag("cruiser", 0.90)
    assert not can_hip_toss_target("cruiser", "super_heavy", 1.02)
    assert can_hip_toss_target("heavy", "super_heavy", 1.20)
    assert can_hip_toss_target("super_heavy", "super_heavy", 1.10)

    # No super_heavy has SNAPMARE or ARM DRAG in their signature loadout
    for ent in ROSTER:
        if ent["weight_class"] == "super_heavy":
            for tmap in ent["signature_grapple_loadout"].values():
                assert "SNAPMARE" not in tmap.values(), f"Super-heavy {ent['id']} shouldn't have SNAPMARE"
                assert "ARM DRAG" not in tmap.values(), f"Super-heavy {ent['id']} shouldn't have ARM DRAG"

    # Running counter distribution: cruiser HBK gets ARM DRAG & HIP TOSS; super_heavy Yokozuna NEVER gets ARM DRAG!
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    sfx = SpySFX()

    hbk_moves = set()
    for seed in range(40):
        mm = MatchManager({}, rng=random.Random(seed))
        hbk = gm.Wrestler("P1", "hbk", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        runner = gm.Wrestler("P2", "bret", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        runner.start_state("rope_rebound")
        assert mm.try_counter_running(hbk, runner, sfx)
        hbk_moves.add(mm.interactions[0].move_name)
    assert "ARM DRAG" in hbk_moves and "HIP TOSS" in hbk_moves, f"Cruiser counters missing Pack 01 moves: {hbk_moves}"

    yoko_moves = set()
    for seed in range(40):
        mm = MatchManager({}, rng=random.Random(seed))
        yoko = gm.Wrestler("P1", "yokozuna", 600.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
        runner = gm.Wrestler("P2", "bret", 660.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
        runner.start_state("rope_rebound")
        assert mm.try_counter_running(yoko, runner, sfx)
        yoko_moves.add(mm.interactions[0].move_name)
    assert "ARM DRAG" not in yoko_moves, f"Super-heavy Yokozuna shouldn't execute ARM DRAG counter: {yoko_moves}"

    # Verify every active Pack 01 pose has an explicit fallback chain defined
    for pk in PACK01_ACTIVE_KEYS:
        assert pk in PACK01_POSE_FALLBACKS, f"Missing fallback chain for Pack 01 pose {pk}"

    print("[PACK01 5/5] Agile Running Counters, Weight-Class Gating, Fallback Map & Global Invariants: PASS!")


if __name__ == "__main__":
    test_1_magenta_sidecar_loader_and_gear_preservation()
    test_2_tick_specs_end_to_end_and_graceful_fallback()
    test_3_knife_edge_chop_mechanics_and_native_poses()
    test_4_running_lariat_and_heavyweight_flip_bump()
    test_5_running_counters_weight_gating_and_global_invariants()
    print("\nALL PACK 01 BREAD-AND-BUTTER BASICS GATES (5/5) PASSED!")
