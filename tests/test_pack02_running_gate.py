"""Pack 02 Automated Verification Gate — Running, Rebound & Counter Attacks (Moves 6-10).

Verifies:
  1. Additive 6x8 (1024x768, 4:3) #FF00FF pure-magenta sidecar sprite loader
     (`assets/<id>_pack02_running_v2.png`) slices all 44 active Pack 02 poses into isolated disk
     cache `assets/cache_32bit/p02_v2/`, skips the 4 reserved `p02_pad_*` cells, preserves Bret Hart
     pink (#E83E98) gear, and keeps `CACHE_VERSION == 26`.
  2. Synchronized 60 Hz tick specs for RUNNING BULLDOG (52t / impact t=30, bounce t=34, `down_prone=True`)
     and LOU THESZ PRESS (74t / slam t=12 + 3 rapid mounted punches t=18, 28, 38 -> 4 damage hits,
     +14 momentum, crowd_pop 0.70, comeback commentary trigger) execute end-to-end with graceful
     fallback when `<id>_pack02_running_v2.png` is absent.
  3. Standing / Running Big Boot (heavy/super_heavy/striker, 4.4/5.2 base, head wear >=7.0, instant KD)
     & Flying Dropkick v2 (cruiser/agile heavy, 4.6 speed/power blend, torso wear >=6.0, gated off for
     super_heavy) with native Pack 02 pose selection.
  4. Shoulder Block / Running Tackle (`resolve_shoulder_block_clash`): super_heavy immovable armor
     bounce-off (`defender_armor_wins` -> `shblock_rebound_stagger` + `vic_armor_recoil`), equal-mass
     mutual `double_knockdown` symmetry, and live collision integration.
  5. Running `X` catch grapple (`try_running_catch_grapple` -> Lou Thesz Press / Running Bulldog),
     comeback counter routing, complete fallback coverage across all 44 keys, and global invariants
     (`CACHE_VERSION == 26`, `len(ROSTER) == 25`, CLASSIC 4-tier untouched).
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
from collision import resolve_all_collisions
from combat_rules import (
    can_use_big_boot,
    can_use_dropkick,
    can_use_lou_thesz_press,
    can_use_running_bulldog,
    limb_zone_for_move,
    resolve_shoulder_block_clash,
)
from commentary import CommentaryEngine
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK02_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
    evaluate_tick_move_frame,
    get_tick_move_spec,
)
from match_manager import MatchManager
from moves import PACK02_RUNNING_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from referee import Referee
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    PACK02_ACTIVE_KEYS,
    PACK02_RESERVED_KEYS,
    PACK02_RUNNING_V2_SHEET_KEYS,
    PACK02_V2_CACHE_VERSION,
    _attach_pack02_running_v2_poses,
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


def _build_synthetic_pack02_sheet(path: str) -> None:
    """Create a 1024x768 (4:3, 6x8 of 128x128) #FF00FF pure-magenta Pack 02 sheet."""
    sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
    sheet.fill((255, 0, 255, 255))
    bret_pink = (232, 62, 152, 255)
    skin = (236, 188, 148, 255)
    outline = (16, 14, 22, 255)

    for ridx, row in enumerate(PACK02_RUNNING_V2_SHEET_KEYS):
        for cidx, key in enumerate(row):
            if key in PACK02_RESERVED_KEYS:
                continue
            ox, oy = cidx * 128, ridx * 128
            pygame.draw.rect(sheet, outline, (ox + 44, oy + 22, 40, 92))
            pygame.draw.rect(sheet, skin, (ox + 52, oy + 24, 24, 20))
            pygame.draw.rect(sheet, bret_pink, (ox + 46, oy + 44, 36, 36))
            pygame.draw.rect(sheet, (28, 28, 36, 255), (ox + 48, oy + 80, 32, 34))
    pygame.image.save(sheet, path)


def test_1_pack02_magenta_sidecar_loader() -> None:
    assert CACHE_VERSION == 26
    assert PACK02_V2_CACHE_VERSION == 1
    assert len(PACK02_ACTIVE_KEYS) == 44
    assert len(PACK02_RESERVED_KEYS) == 4

    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "bret_pack02_running_v2.png")
        _build_synthetic_pack02_sheet(sheet_p)

        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((200, 180, 160, 255))
        w_dict = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}

        w_dict = _attach_pack02_running_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict)
        for key in PACK02_ACTIVE_KEYS:
            assert key in w_dict, f"Missing Pack 02 active pose: {key}"
            assert len(w_dict[key]["R"]) == 1 and len(w_dict[key]["L"]) == 1
            assert key in w_dict["_fg_anchors"]
        for pad_k in PACK02_RESERVED_KEYS:
            assert pad_k not in w_dict, f"Reserved Pack 02 pad leaked: {pad_k}"

        meta_p = os.path.join(tmpdir, "cache_32bit", "p02_v2", "p02v2_bret.json")
        atlas_p = os.path.join(tmpdir, "cache_32bit", "p02_v2", "atlas_p02v2_bret.png")
        assert os.path.exists(meta_p) and os.path.exists(atlas_p)

        # Verify cache reload path
        w_dict2 = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        w_dict2 = _attach_pack02_running_v2_poses(tmpdir, ROSTER_BY_ID["bret"], w_dict2)
        for key in PACK02_ACTIVE_KEYS:
            assert key in w_dict2

    print("[PACK02 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p02_v2 cache): PASS!")


def test_2_running_bulldog_and_multi_hit_thesz_press() -> None:
    assert PACK02_RUNNING_MOVES.issubset(ROYAL_RUMBLE_STANDARD_MOVES)
    bd_spec = get_tick_move_spec("RUNNING BULLDOG")
    tp_spec = get_tick_move_spec("LOU THESZ PRESS")
    assert bd_spec is not None and tp_spec is not None
    assert bd_spec.end_tick == 52 and bd_spec.primary_impact_tick == 30 and bd_spec.secondary_landing_tick == 34
    assert bd_spec.defender_end_state == "down_prone"
    assert tp_spec.end_tick == 74 and tp_spec.primary_impact_tick == 12 and len(tp_spec.multi_impact_ticks) == 3

    for mv, spec in (("RUNNING BULLDOG", bd_spec), ("LOU THESZ PRESS", tp_spec)):
        for tk in range(spec.end_tick):
            mf, row, _ = evaluate_tick_move_frame(mv, tk)
            assert mf.atk_angle == 0 and mf.vic_angle == 0 and row.t0 <= tk <= row.t1

    austin_anims = load_single_wrestler_32bit(str(ASSETS), "austin")
    bret_anims = load_single_wrestler_32bit(str(ASSETS), "bret")
    sfx = SpySFX()
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})
    match.commentary = CommentaryEngine()

    # 2a. Running Bulldog -> single-hit slam, bounce cue at t=34, head wear >=7.5, defender ends down_prone=True!
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    wa = gm.Wrestler("P1", "bret", 580.0, 385.0, "R", bret_anims, team_id=0, control="P1")
    wb = gm.Wrestler("P2", "austin", 640.0, 385.0, "L", austin_anims, team_id=1, control="CPU")
    match.try_grapple(wa, wb, sfx)
    it = match.interactions[0]
    it._enter_choose(wa, wb)
    it.start_throw("RUNNING BULLDOG", sfx, match, callouts=callouts, allow_reverse=False)
    dmg_hits = 0
    prev_d = wb.damage
    for _ in range(70):
        if it.done:
            break
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[wa, wb], crowd_fx=crowd)
        if wb.damage > prev_d + 1e-6:
            dmg_hits += 1
            prev_d = wb.damage
        s_a, _ = wa.current_frame()
        s_b, _ = wb.current_frame()
        assert s_a.get_width() > 0 and s_b.get_width() > 0
    assert it.done and dmg_hits == 1
    assert wa.state == "idle" and wb.state == "down" and wb.down_prone is True
    assert wb.limb_head >= 7.5 and "bounce" in sfx.cues and wa.momentum >= 8.9

    # 2b. Lou Thesz Press & Mounted Punches -> 4 distinct damage hits (t=12 slam + t=18, 28, 38 punches), +14 mom, head>=8.5, torso>=2.0, crowd_pop 0.70!
    match.reset()
    match.commentary = CommentaryEngine()
    sfx.cues.clear(); sfx.pops.clear()
    sparks, waves, dusts, callouts, trails = [], [], [], [], []
    austin = gm.Wrestler("P1", "austin", 580.0, 385.0, "R", austin_anims, team_id=0, control="P1")
    bret = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", bret_anims, team_id=1, control="CPU")
    match.try_grapple(austin, bret, sfx)
    it2 = match.interactions[0]
    it2._enter_choose(austin, bret)
    it2.start_throw("LOU THESZ PRESS", sfx, match, callouts=callouts, allow_reverse=False)
    tp_hits = 0
    prev_d2 = bret.damage
    for _ in range(95):
        if it2.done:
            break
        match.update(FIXED_DT, ring, ref, sfx, sparks, waves, dusts, callouts, trails, gm.spawn_slam_fx, wrestlers=[austin, bret], crowd_fx=crowd)
        if bret.damage > prev_d2 + 1e-6:
            tp_hits += 1
            prev_d2 = bret.damage
    assert it2.done, "Lou Thesz Press did not complete"
    assert tp_hits == 4, f"Expected 4 hits (1 slam + 3 mounted punches), got {tp_hits}"
    assert austin.state == "idle" and bret.state == "down"
    assert bret.limb_torso >= 2.0 and bret.limb_head >= 8.5
    assert austin.momentum >= 13.9, f"Expected +14 momentum from Lou Thesz Press, got {austin.momentum}"
    assert "punch_1" in sfx.cues and "punch_2" in sfx.cues and "punch_3" in sfx.cues
    assert any(p >= 0.70 for p in sfx.pops)
    assert match.commentary.current is not None, "Expected comeback commentary trigger on Lou Thesz Press!"

    print("[PACK02 2/5] 60 Hz Running Bulldog (52t, down_prone) & Lou Thesz Press (74t, 4 hits, +14 mom, comeback): PASS!")


def test_3_big_boot_and_flying_dropkick_v2() -> None:
    sfx = SpySFX()
    with tempfile.TemporaryDirectory() as tmpdir:
        sheet_p = os.path.join(tmpdir, "hogan_pack02_running_v2.png")
        _build_synthetic_pack02_sheet(sheet_p)
        idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
        idle_s.fill((220, 200, 180, 255))
        p02_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "kick": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}, "fall": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
        p02_anims = _attach_pack02_running_v2_poses(tmpdir, ROSTER_BY_ID["hogan"], p02_anims)

        # Standing Big Boot (Hogan, heavy -> can_use_big_boot=True)
        hogan = gm.Wrestler("P1", "hogan", 560.0, 385.0, "R", p02_anims, team_id=0, control="P1")
        vic = gm.Wrestler("P2", "bret", 630.0, 385.0, "L", p02_anims, team_id=1, control="CPU")
        assert can_use_big_boot(hogan.weight_class, hogan.ai_style)
        hogan.trigger_kick(sfx)
        assert hogan.strike_variant == "big_boot" and abs(hogan.stamina - 94.5) < 1e-6
        hogan.state_time = 0.14
        hogan.current_frame()
        assert not hogan.last_anim_fallback_used, "Pack 02 bigboot_extend should render natively!"
        kd, _, _, _, _ = vic.take_hit(hogan, True, sfx, is_kick=True)
        assert kd and vic.state == "fall" and vic.hit_reaction_variant == "boot_jaw"
        assert vic.limb_head >= 7.0 and hogan.momentum >= 7.0
        vic.current_frame()
        assert not vic.last_anim_fallback_used

        # Flying Dropkick v2 (HBK, cruiser speed=1.07 -> can_use_dropkick=True)
        hbk = gm.Wrestler("P1", "hbk", 560.0, 385.0, "R", p02_anims, team_id=0, control="P1")
        vic2 = gm.Wrestler("P2", "bret", 630.0, 385.0, "L", p02_anims, team_id=1, control="CPU")
        assert can_use_dropkick(hbk.weight_class, hbk.speed_mult)
        hbk.start_state("rope_rebound")
        hbk.trigger_kick(sfx)
        assert hbk.strike_variant == "dropkick_v2" and hbk.vz > 0.0 and abs(hbk.stamina - 93.5) < 1e-6
        hbk.state_time = 0.18
        hbk.current_frame()
        assert not hbk.last_anim_fallback_used, "Pack 02 dk_extend_2 should render natively!"
        kd2, _, _, _, _ = vic2.take_hit(hbk, True, sfx, is_kick=True)
        assert kd2 and vic2.state == "fall" and vic2.hit_reaction_variant == "dk_blast"
        assert vic2.limb_torso >= 6.0 and hbk.momentum >= 8.0

        # Super-heavy Yokozuna running B stays grounded Shoulder/Body Block (`shblock`, vz==0)
        yoko = gm.Wrestler("P1", "yokozuna", 560.0, 385.0, "R", p02_anims, team_id=0, control="P1")
        assert not can_use_dropkick(yoko.weight_class, yoko.speed_mult)
        yoko.start_state("rope_rebound")
        yoko.trigger_kick(sfx)
        assert yoko.strike_variant == "shblock" and yoko.vz == 0.0

    print("[PACK02 3/5] Standing/Running Big Boot, Flying Dropkick v2 & Super-Heavy Body Block Native Poses: PASS!")


def test_4_shoulder_block_armor_clash_and_symmetry() -> None:
    # Pure clash rule checks
    assert resolve_shoulder_block_clash("cruiser", "super_heavy", defender_running=False) == "defender_armor_wins"
    assert resolve_shoulder_block_clash("cruiser", "super_heavy", defender_running=True) == "defender_armor_wins"
    assert resolve_shoulder_block_clash("super_heavy", "cruiser", defender_running=True) == "attacker_wins"
    assert resolve_shoulder_block_clash("heavy", "heavy", atk_power=1.08, def_power=1.06, defender_running=True) == "double_knockdown"
    assert resolve_shoulder_block_clash("heavy", "cruiser", defender_blocking=True) == "defender_armor_wins"

    # Live collision test: Cruiser (HBK) runs into Super-Heavy (Yokozuna) -> HBK bounces off!
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    ring = WrestlingRing(assets_dir=None)
    ref = Referee(None)
    crowd = ArenaCrowdFX()
    match = MatchManager({})
    sfx = SpySFX()
    sparks, waves, dusts, callouts = [], [], [], []

    hbk = gm.Wrestler("P1", "hbk", 590.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    yoko = gm.Wrestler("P2", "yokozuna", 610.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
    hbk.start_state("rope_run"); hbk.vx = 520.0; hbk.prev_x = 570.0
    yoko.start_state("rope_run"); yoko.vx = -520.0; yoko.prev_x = 630.0

    resolve_all_collisions(
        [hbk, yoko], match, [], ring, ref, None, sfx, sparks, waves, dusts, crowd, callouts,
        FIXED_DT, False, gm.spawn_slam_fx, gm.HitSpark,
    )
    assert hbk.state == "fall" and hbk.hit_reaction_variant == "shblock_rebound", f"HBK should bounce off Yokozuna, got {hbk.state}/{hbk.hit_reaction_variant}"
    assert yoko.state != "fall" and yoko.hit_reaction_variant == "armor_recoil"

    print("[PACK02 4/5] Shoulder Block / Running Tackle (Super-Heavy Armor Bounce & Mutual Clash): PASS!")


def test_5_running_catch_grapples_gating_and_invariants() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["LOW"] == {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"] == {"A": "VERTICAL SUPLEX", "B": "PILEDRIVER", "X": "HEADBUTT", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["HIGH"] == {"A": "POWERBOMB", "B": "SPINEBUSTER", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"}
    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["CRITICAL"] == {"A": "RAZOR'S EDGE", "B": "SPEAR", "X": "F5", "Y": "IRISH WHIP"}

    assert limb_zone_for_move("BIG BOOT") == "head"
    assert limb_zone_for_move("FLYING DROPKICK") == "torso"
    assert limb_zone_for_move("SHOULDER BLOCK") == "torso"
    assert limb_zone_for_move("RUNNING BULLDOG") == "head"
    assert limb_zone_for_move("LOU THESZ PRESS") == "head"

    assert can_use_running_bulldog("cruiser") and can_use_running_bulldog("heavy") and not can_use_running_bulldog("super_heavy")
    assert can_use_lou_thesz_press("brawler", "heavy") and can_use_lou_thesz_press("allrounder", "heavy")
    assert not can_use_lou_thesz_press("brawler", "super_heavy") and not can_use_lou_thesz_press("technical", "cruiser")

    # Running X catch grapple: Austin (brawler, comeback) -> Lou Thesz Press; Bret (technical) -> Running Bulldog; Yokozuna -> False!
    idle_s = pygame.Surface((44, 92), pygame.SRCALPHA)
    dummy_anims = {"idle": {"R": [(idle_s, 22)], "L": [(idle_s, 22)]}}
    sfx = SpySFX()

    mm = MatchManager({}, rng=random.Random(7))
    austin = gm.Wrestler("P1", "austin", 580.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    target = gm.Wrestler("P2", "bret", 640.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
    austin.start_state("rope_rebound"); austin.damage = 65.0; austin.momentum = 65.0
    assert mm.try_running_catch_grapple(austin, target, sfx)
    assert mm.interactions[0].move_name == "LOU THESZ PRESS"

    mm2 = MatchManager({}, rng=random.Random(7))
    bret = gm.Wrestler("P1", "bret", 580.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    target2 = gm.Wrestler("P2", "austin", 640.0, 385.0, "L", dummy_anims, team_id=1, control="CPU")
    bret.start_state("rope_rebound")
    assert mm2.try_running_catch_grapple(bret, target2, sfx)
    assert mm2.interactions[0].move_name == "RUNNING BULLDOG"

    mm3 = MatchManager({}, rng=random.Random(7))
    yoko = gm.Wrestler("P1", "yokozuna", 580.0, 385.0, "R", dummy_anims, team_id=0, control="P1")
    yoko.start_state("rope_rebound")
    assert not mm3.try_running_catch_grapple(yoko, target2, sfx)

    # Every active Pack 02 pose has an explicit fallback chain in PACK02_POSE_FALLBACKS & PACK_V2_POSE_FALLBACKS
    for pk in PACK02_ACTIVE_KEYS:
        assert pk in PACK02_POSE_FALLBACKS and pk in PACK_V2_POSE_FALLBACKS, f"Missing fallback for Pack 02 pose {pk}"

    print("[PACK02 5/5] Running Catch Grapples, Weight/Style Gating, Fallback Map & Global Invariants: PASS!")


if __name__ == "__main__":
    test_1_pack02_magenta_sidecar_loader()
    test_2_running_bulldog_and_multi_hit_thesz_press()
    test_3_big_boot_and_flying_dropkick_v2()
    test_4_shoulder_block_armor_clash_and_symmetry()
    test_5_running_catch_grapples_gating_and_invariants()
    print("\nALL PACK 02 RUNNING & REBOUND ATTACKS GATES (5/5) PASSED!")
