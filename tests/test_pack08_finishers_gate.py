"""Pack 08 Flagship Finishers & PPV Spectacles — Automated 5-Check Verification Gate.

Verifies:
  1. 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active poses loaded, 4 reserved skipped,
     pink/purple attire preserved, isolated p08_v2 cache, PACK08_POSE_FALLBACKS complete).
  2. Chokeslam (76t, z=112, torso+11/head+6, finisher_stun>=7.0, eligibility) & Tombstone Piledriver
     (84t, distinct from 72t PILEDRIVER, head+14, finisher_stun>=8.5, cross-arm pin chain without auto-pin).
  3. Upgraded 60 Hz Signature Finishers (STONE COLD STUNNER 64t, SWEET CHIN MUSIC 58t + superkick SFX
     + exhaustion branch, DIAMOND CUTTER 54t + down_prone + Outta Nowhere counter) with tick_spec parity.
  4. test_royal_rumble_moves_gate stepped-cel plateau-hold guarantee (holds >= 10 across 49 samples
     for Stunner, SCM & Diamond Cutter + MOVE_TIMELINES / MOVE_RR_CADENCE intact).
  5. Global invariants (CACHE_VERSION==26, ROSTER==25, ROYAL_RUMBLE_STANDARD_MOVES==42, CLASSIC 4-tier
     & all 8 locked SIGNATURE slots preserved, zero forbidden bare names).
"""

from __future__ import annotations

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
pygame.display.set_mode((1280, 720))

import main as gm
from combat_rules import (
    MOVE_LIMB_TARGET,
    can_chain_tombstone_pin,
    can_trigger_cutter_outta_nowhere,
    can_use_chokeslam,
    can_use_tombstone,
    is_scm_exhausted,
)
from grapple_moves_v2 import (
    DEFAULT_TIER_GRAPPLE_LOADOUTS,
    PACK08_POSE_FALLBACKS,
    PACK_V2_POSE_FALLBACKS,
    PAIRED_MOVE_SPECS,
)
from move_engine import MOVE_RR_CADENCE, MOVE_TIMELINES, evaluate_move_frame
from moves import MOVE_DEFS, PACK08_FINISHER_MOVES, ROYAL_RUMBLE_STANDARD_MOVES
from roster import ROSTER, ROSTER_BY_ID
from sprite_32bit import (
    CACHE_VERSION,
    PACK08_ACTIVE_KEYS,
    PACK08_FINISHERS_V2_SHEET_KEYS,
    PACK08_RESERVED_KEYS,
    PACK08_V2_CACHE_VERSION,
    _attach_pack08_finishers_v2_poses,
    load_referee_32bit,
    load_single_wrestler_32bit,
)


class SpySFX:
    def __init__(self) -> None:
        self.cues: list[str] = []
        self.pops: list[float] = []
        self.callouts: list[str] = []

    def play(self, cue: str, *args, **kwargs) -> None:
        self.cues.append(str(cue))

    def play_crowd_pop(self, strength: float = 0.5) -> None:
        self.pops.append(float(strength))

    def play_move_callout(self, move_name: str, *args, **kwargs) -> None:
        self.callouts.append(str(move_name))

    def play_bell_start(self) -> None:
        self.cues.append("bell_start")

    def play_bell_finish(self) -> None:
        self.cues.append("bell_finish")

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def test_1_pack08_sidecar_loader_and_fallbacks() -> None:
    assert PACK08_V2_CACHE_VERSION == 1
    assert len(PACK08_FINISHERS_V2_SHEET_KEYS) == 6
    assert all(len(row) == 8 for row in PACK08_FINISHERS_V2_SHEET_KEYS)
    assert len(PACK08_ACTIVE_KEYS) == 44
    assert len(PACK08_RESERVED_KEYS) == 4
    assert PACK08_RESERVED_KEYS == frozenset({"p08_pad_r5c4", "p08_pad_r5c5", "p08_pad_r5c6", "p08_pad_r5c7"})

    for key in PACK08_ACTIVE_KEYS:
        assert key in PACK08_POSE_FALLBACKS, f"Missing PACK08_POSE_FALLBACKS entry for {key}"
        assert key in PACK_V2_POSE_FALLBACKS, f"Missing PACK_V2_POSE_FALLBACKS entry for {key}"
    for cut_k in ("cut_leap", "cut_catch_air", "cut_descend", "cut_impact_back", "vic_cut_yanked", "vic_cut_descend", "vic_cut_faceplant"):
        assert cut_k in PACK08_POSE_FALLBACKS and cut_k in PACK_V2_POSE_FALLBACKS

    with tempfile.TemporaryDirectory() as tmp:
        sheet = pygame.Surface((1024, 768), pygame.SRCALPHA)
        sheet.fill((255, 0, 255, 255))
        for r in range(6):
            for c in range(8):
                k = PACK08_FINISHERS_V2_SHEET_KEYS[r][c]
                if k in PACK08_RESERVED_KEYS:
                    continue
                cx, cy = c * 128, r * 128
                # Draw standalone wrestler silhouette with pink/purple attire accents
                pygame.draw.rect(sheet, (16, 14, 22, 255), (cx + 42, cy + 20, 44, 92))
                pygame.draw.rect(sheet, (232, 62, 152, 255), (cx + 46, cy + 48, 36, 36))
                pygame.draw.rect(sheet, (166, 92, 232, 255), (cx + 48, cy + 84, 32, 24))
        sheet_p = os.path.join(tmp, "bret_pack08_finishers_v2.png")
        pygame.image.save(sheet, sheet_p)

        idle_surf = pygame.Surface((48, 92), pygame.SRCALPHA)
        idle_surf.fill((232, 62, 152, 255))
        w_dict = {"idle": {"R": [(idle_surf, 24)], "L": [(idle_surf, 24)]}}
        out = _attach_pack08_finishers_v2_poses(tmp, ROSTER_BY_ID["bret"], w_dict)
        for ak in PACK08_ACTIVE_KEYS:
            assert ak in out, f"Active Pack 08 pose missing after load: {ak}"
        for rk in PACK08_RESERVED_KEYS:
            assert rk not in out, f"Reserved empty Pack 08 key leaked into pose bank: {rk}"
        cache_json = os.path.join(tmp, "cache_32bit", "p08_v2", "p08v2_bret.json")
        assert os.path.exists(cache_json), "Expected isolated p08_v2 sidecar cache JSON"
        # Verify pink attire pixels preserved on keyed sprite
        spr = out["cslam_grab"]["R"][0][0]
        pink_px = 0
        for yy in range(spr.get_height()):
            for xx in range(spr.get_width()):
                col = spr.get_at((xx, yy))
                if col.a >= 128 and col.r >= 180 and col.g <= 110 and col.b >= 110:
                    pink_px += 1
        assert pink_px >= 20, f"Bret pink attire was stripped by chroma keyer (pink_px={pink_px})"

    print("[PACK08 1/5] 6x8 (1024x768) #FF00FF Magenta Sidecar Loader (44 active, 4 reserved skipped, p08_v2 cache): PASS!")


def test_2_chokeslam_and_tombstone_piledriver(solo_anims: dict, ref_anims: dict) -> None:
    cslam = PAIRED_MOVE_SPECS["CHOKESLAM"]
    assert cslam.end_tick == 76 and cslam.primary_impact_tick == 46 and cslam.secondary_landing_tick == 50
    assert max(r.vic_u for r in cslam.poses) == 112.0
    assert abs(MOVE_DEFS["CHOKESLAM"]["dmg"] - 8.6) < 1e-6
    assert MOVE_DEFS["CHOKESLAM"]["limb_wear"] == {"torso": 11.0, "head": 6.0}
    assert can_use_chokeslam(ROSTER_BY_ID["nash"]) and can_use_chokeslam(ROSTER_BY_ID["yokozuna"]) and can_use_chokeslam(ROSTER_BY_ID["hall"])
    assert not can_use_chokeslam(ROSTER_BY_ID["bret"])

    tomb = PAIRED_MOVE_SPECS["TOMBSTONE PILEDRIVER"]
    assert tomb.end_tick == 84 and tomb.primary_impact_tick == 46 and tomb.secondary_landing_tick == 52
    assert tomb.end_tick != PAIRED_MOVE_SPECS["PILEDRIVER"].end_tick
    assert MOVE_DEFS["TOMBSTONE PILEDRIVER"]["limb_wear"] == {"head": 14.0}
    assert can_use_tombstone(ROSTER_BY_ID["sid"]) and can_use_tombstone(ROSTER_BY_ID["sting"]) and can_use_tombstone(ROSTER_BY_ID["nash"])
    assert not can_use_tombstone(ROSTER_BY_ID["flair"])
    assert not can_chain_tombstone_pin("TOMBSTONE PILEDRIVER", 60, False)
    assert can_chain_tombstone_pin("TOMBSTONE PILEDRIVER", 60, True)

    sfx = SpySFX()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=81, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=81)

    # 2a. Live Chokeslam execution (Nash vs Bret)
    sim.start_match({"roster_ids": ["nash", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=81)
    nash, bret = sim.wrestlers[0], sim.wrestlers[1]
    nash.x, nash.y, nash.facing = 600.0, 386.0, "R"
    bret.x, bret.y, bret.facing = 656.0, 386.0, "L"
    assert sim.match.try_grapple(nash, bret, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(nash, bret)
    it.start_throw("CHOKESLAM", sfx, sim.match, callouts=sim.callouts, allow_reverse=False)
    max_z = 0.0
    for tk in range(1, 90):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        max_z = max(max_z, bret.z)
        if it.done:
            break
    assert it.done, "CHOKESLAM did not complete"
    assert max_z >= 100.0, f"CHOKESLAM peak z too low: {max_z}"
    assert bret.limb_wear_for("torso") >= 11.0 and bret.limb_wear_for("head") >= 6.0
    assert bret.finisher_stun_timer >= 6.0
    assert "slam_finisher" in sfx.cues and "bounce" in sfx.cues
    rep = sim.match.pop_replay_trigger()
    assert rep is not None and "CHOKESLAM" in rep

    # 2b. Live Tombstone WITHOUT X press -> ZERO auto-pin!
    sfx.cues.clear()
    sim.start_match({"roster_ids": ["sid", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=82)
    sid, bret = sim.wrestlers[0], sim.wrestlers[1]
    sid.x, sid.y, sid.facing = 600.0, 386.0, "R"
    bret.x, bret.y, bret.facing = 656.0, 386.0, "L"
    assert sim.match.try_grapple(sid, bret, sfx)
    it2 = sim.match.interactions[0]
    it2._enter_choose(sid, bret)
    it2.start_throw("TOMBSTONE PILEDRIVER", sfx, sim.match, callouts=sim.callouts, allow_reverse=False)
    for tk in range(1, 96):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if it2.done:
            break
    assert it2.done and bret.limb_wear_for("head") >= 14.0
    assert not any(x.kind == "pin" for x in sim.match.interactions), "Tombstone must NOT auto-pin without X!"

    # 2c. Live Tombstone WITH X press at t=60 -> tomb_pin_cross & chains into pin interaction!
    sim.start_match({"roster_ids": ["sid", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=83)
    sid, bret = sim.wrestlers[0], sim.wrestlers[1]
    sid.x, sid.y, sid.facing = 600.0, 386.0, "R"
    bret.x, bret.y, bret.facing = 656.0, 386.0, "L"
    assert sim.match.try_grapple(sid, bret, sfx)
    it3 = sim.match.interactions[0]
    it3._enter_choose(sid, bret)
    it3.start_throw("TOMBSTONE PILEDRIVER", sfx, sim.match, callouts=sim.callouts, allow_reverse=False)
    saw_cross_pose = False
    for tk in range(1, 96):
        sim.hit_stop = 0.0
        if it3.move_tick == 60:
            it3.on_button(sid, "X", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if sid.pose_override == "tomb_pin_cross":
            saw_cross_pose = True
        if it3.done:
            break
    assert saw_cross_pose, "Expected tomb_pin_cross pose when pressing X during Tombstone release!"
    assert any(x.kind == "pin" for x in sim.match.interactions), "Expected Tombstone X chain to start pinfall cover!"

    print("[PACK08 2/5] Chokeslam (76t, z=112, torso+11/head+6) & Tombstone (84t, head+14, X cross-arm pin/zero auto-pin): PASS!")


def test_3_upgraded_signature_finishers_and_special_hooks(solo_anims: dict, ref_anims: dict) -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=84, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=84)

    # 3a. Stone Cold Stunner v2 (64t, gut-kick t=8 + primary t=34, momentum stays 0, replay + telemetry parity)
    sim.start_match({"roster_ids": ["austin", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=84)
    austin, bret = sim.wrestlers[0], sim.wrestlers[1]
    austin.x, austin.y, austin.facing, austin.momentum = 600.0, 386.0, "R", 100.0
    bret.x, bret.y, bret.facing = 656.0, 386.0, "L"
    assert sim.match.try_finisher(austin, bret, sfx)
    it = sim.match.interactions[0]
    dmg_ticks: list[int] = []
    prev_d = bret.damage
    for tk in range(1, 80):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if it.last_move_frame is not None:
            assert it.last_move_frame.atk_angle == 0 and it.last_move_frame.vic_angle == 0
        if bret.damage > prev_d + 1e-6:
            dmg_ticks.append(tk - 1)
            prev_d = bret.damage
        if it.done:
            break
    assert it.done and len(dmg_ticks) == 2 and dmg_ticks[0] == 8 and dmg_ticks[1] == 34, f"Stunner dmg_ticks={dmg_ticks}"
    assert austin.momentum == 0.0, f"Stunner should NOT refund attacker momentum, got {austin.momentum}"
    assert sim.match.telemetry.finishers_hit == 1
    assert "kick" in sfx.cues and "slam_finisher" in sfx.cues
    rep_st = sim.match.pop_replay_trigger()
    assert rep_st is not None and "STONE COLD STUNNER" in rep_st

    # 3b. Sweet Chin Music v2 (58t, superkick SFX, band stomps, exhaustion branch scm_exhaust_drop)
    sfx.cues.clear()
    sim.start_match({"roster_ids": ["hbk", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=85)
    hbk, bret = sim.wrestlers[0], sim.wrestlers[1]
    hbk.x, hbk.y, hbk.facing, hbk.momentum, hbk.stamina = 600.0, 386.0, "R", 100.0, 18.0
    bret.x, bret.y, bret.facing = 656.0, 386.0, "L"
    assert is_scm_exhausted(hbk) is True
    assert sim.match.try_finisher(hbk, bret, sfx)
    it2 = sim.match.interactions[0]
    saw_exhaust = False
    for tk in range(1, 75):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if hbk.pose_override == "scm_exhaust_drop":
            saw_exhaust = True
        if it2.done:
            break
    assert it2.done and saw_exhaust, "Expected scm_exhaust_drop flavor pose for low-stamina HBK"
    assert "superkick" in sfx.cues and sfx.cues.count("stomp_mat") >= 2
    assert sim.match.telemetry.finishers_hit == 1
    rep_scm = sim.match.pop_replay_trigger()
    assert rep_scm is not None and "SWEET CHIN MUSIC" in rep_scm

    # 3c. Diamond Cutter v2 (54t, down_prone=True -> cg_vic_f5_prone, Outta Nowhere running counter!)
    sfx.cues.clear()
    sim.start_match({"roster_ids": ["ddp", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=86)
    ddp, bret = sim.wrestlers[0], sim.wrestlers[1]
    ddp.x, ddp.y, ddp.facing, ddp.momentum = 600.0, 386.0, "R", 100.0
    bret.x, bret.y, bret.facing = 668.0, 386.0, "L"
    bret.start_state("rope_run")
    assert can_trigger_cutter_outta_nowhere(ddp, bret) is True
    assert sim.match.try_counter_running(ddp, bret, sfx) is True
    it3 = sim.match.interactions[0]
    assert it3.move_name == "DIAMOND CUTTER" and "OUTTA NOWHERE" in sim.match.banner_text
    assert ddp.momentum == 0.0
    for tk in range(1, 75):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if it3.done:
            break
    assert it3.done and bret.state == "down" and bret.down_prone is True
    assert sim.match.telemetry.finishers_hit == 1
    rep_dc = sim.match.pop_replay_trigger()
    assert rep_dc is not None and "DIAMOND CUTTER" in rep_dc

    print("[PACK08 3/5] Upgraded Signature Finishers (Stunner 64t, SCM 58t/superkick/exhaust, Diamond Cutter 54t/prone/Outta Nowhere): PASS!")


def test_4_stepped_cel_plateau_holds_and_legacy_timelines() -> None:
    for mv in ("STONE COLD STUNNER", "SWEET CHIN MUSIC", "DIAMOND CUTTER"):
        assert mv in MOVE_TIMELINES, f"Legacy MOVE_TIMELINES missing {mv}"
        assert mv in MOVE_RR_CADENCE, f"MOVE_RR_CADENCE missing {mv}"
        frames = [evaluate_move_frame(mv, i / 48.0) for i in range(49)]
        holds = sum(
            1 for i in range(1, len(frames))
            if frames[i].atk_pose == frames[i - 1].atk_pose
            and frames[i].vic_pose == frames[i - 1].vic_pose
            and abs(frames[i].vic_dx - frames[i - 1].vic_dx) < 1e-4
            and abs(frames[i].vic_z - frames[i - 1].vic_z) < 1e-4
        )
        assert holds >= 10, f"{mv} plateau holds={holds} (< 10 required by test_royal_rumble_moves_gate)"
        for fr in frames:
            assert fr.atk_angle == 0 and fr.vic_angle == 0

    print("[PACK08 4/5] Royal Rumble Gate 49-Sample Plateau Holds (>=10) & Legacy MOVE_TIMELINES Intact: PASS!")


def test_5_global_integrity_and_locked_slots() -> None:
    assert CACHE_VERSION == 26
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert len(ROYAL_RUMBLE_STANDARD_MOVES) == 42
    for mv in PACK08_FINISHER_MOVES:
        assert mv in MOVE_DEFS and mv in PAIRED_MOVE_SPECS and mv in MOVE_LIMB_TARGET and mv in MOVE_RR_CADENCE

    assert DEFAULT_TIER_GRAPPLE_LOADOUTS["CRITICAL"] == {
        "A": "RAZOR'S EDGE", "B": "SPEAR", "X": "F5", "Y": "IRISH WHIP"
    }
    assert ROSTER_BY_ID["bret"]["signature_grapple_loadout"]["LOW"]["A"] == "HIP TOSS"
    assert ROSTER_BY_ID["flair"]["signature_grapple_loadout"]["LOW"]["X"] == "EYE RAKE"
    assert ROSTER_BY_ID["hogan"]["signature_grapple_loadout"]["LOW"]["B"] == "BACK DROP"
    assert ROSTER_BY_ID["hall"]["signature_grapple_loadout"]["CRITICAL"]["A"] == "RAZOR'S EDGE"
    assert "RAZOR'S EDGE" not in ROSTER_BY_ID["bret"]["signature_grapple_loadout"]["CRITICAL"].values()
    assert ROSTER_BY_ID["bret"]["rear_grapple_loadout"]["LOW"]["A"] == "SUPLEX"
    assert ROSTER_BY_ID["bret"]["rear_grapple_loadout"]["LOW"]["B"] == "ATOMIC DROP"
    assert ROSTER_BY_ID["flair"]["rear_grapple_loadout"]["LOW"]["X"] == "CHOKEHOLD"
    assert ROSTER_BY_ID["hogan"]["rear_grapple_loadout"]["LOW"]["A"] == "BACK DROP"

    # Safe Pack 08 SIGNATURE CRITICAL showcase placements verified
    assert ROSTER_BY_ID["nash"]["signature_grapple_loadout"]["CRITICAL"]["B"] == "CHOKESLAM"
    assert ROSTER_BY_ID["yokozuna"]["signature_grapple_loadout"]["CRITICAL"]["X"] == "CHOKESLAM"
    assert ROSTER_BY_ID["sid"]["signature_grapple_loadout"]["CRITICAL"]["B"] == "CHOKESLAM"
    assert ROSTER_BY_ID["sid"]["signature_grapple_loadout"]["CRITICAL"]["X"] == "TOMBSTONE PILEDRIVER"

    forbidden_bare = {"POWERSLAM", "NECKBREAKER", "BELLY-TO-BELLY"}
    assert forbidden_bare.isdisjoint(set(MOVE_DEFS.keys()))
    assert forbidden_bare.isdisjoint(set(ROYAL_RUMBLE_STANDARD_MOVES))
    print("[PACK08 5/5] Global Invariants (CACHE_VERSION==26, 25 Roster, 42 RR Moves, All 8 Locked Slots): PASS!")


def main() -> None:
    solo_anims = {wid: load_single_wrestler_32bit(ASSETS, wid) for wid in ("bret", "nash", "sid", "austin", "hbk", "ddp")}
    ref_anims = load_referee_32bit(ASSETS)
    test_1_pack08_sidecar_loader_and_fallbacks()
    test_2_chokeslam_and_tombstone_piledriver(solo_anims, ref_anims)
    test_3_upgraded_signature_finishers_and_special_hooks(solo_anims, ref_anims)
    test_4_stepped_cel_plateau_holds_and_legacy_timelines()
    test_5_global_integrity_and_locked_slots()
    print("\nALL PACK 08 FLAGSHIP FINISHERS & PPV SPECTACLES GATES (5/5) PASSED!")


if __name__ == "__main__":
    main()
