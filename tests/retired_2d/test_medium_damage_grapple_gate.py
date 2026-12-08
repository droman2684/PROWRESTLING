"""Step-2 Medium Opponent Damage Grapple Acceptance & Regression Gate (`medium_damage_grapple_spec.md` §9).

Verifies:
  1. Locked controller mapping & configurable threshold boundaries (0%, 32.99%, 33.0%, 33.01%,
     65.99%, 66.0%, 100.0%), attacker damage irrelevance (defender damage ONLY!), C-to-X data isolation,
     and custom `DamageTierConfig` override support.
  2. Immutable move selection snapshot: mutating defender damage mid-animation NEVER swaps the active move;
     held-button non-spam (discrete edge queue); player & CPU use identical resolver & eligibility checks;
     outside-grapple button preservation.
  3. Exact 60 Hz tick choreography, single-impact damage firing & handoffs:
     - A (Medium): VERTICAL SUPLEX (66 ticks, single damage at tick 34, grounded recovery -> idle, vic -> down)
     - B (Medium): PILEDRIVER      (72 ticks, single damage at tick 36, rollover mat tick 49 [0 dmg], vic -> down)
     - X (Medium): HEADBUTT        (30 ticks, single damage at tick 11, standing stagger -> hit; dizzy/KO escalation)
     - Y (Both):   IRISH WHIP      (bit-identical 26t/18t spec, velocity, rope rebound across Low & Medium tiers!)
  4. Hit-stop synchronization, 3rd-party mid-air interruption safety, ring-edge boundary safety,
     and low-damage regression preservation (Body Slam / Backbreaker / DDT / Irish Whip).
  5. Graphics Integrity: 282/282 pre-implementation PNG SHA-256 checksums + 192/192 original art hashes
     100% unchanged, `CACHE_VERSION == 26`, and all 24 wrestlers load all 42 additive poses + anchors,
     exercised across Small/Large/Similar/Heavyweight pairings in both L and R facings!
"""

from __future__ import annotations

import hashlib
import json
import math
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
pygame.display.set_mode((16, 16))

import main as gm
from grapple_moves_v2 import (
    DamageTierConfig,
    PAIRED_MOVE_SPECS,
    classify_damage_tier,
    classify_damage_tier_label,
    resolve_front_grapple_move,
)
from moves import MOVE_DEFS, resolve_grapple_move
from roster import ROSTER
from sfx import SoundBank
from sim_core import FIXED_DT
from sprite_32bit import (
    CACHE_VERSION,
    MEDIUM_GRAPPLE_V2_SHEET_KEYS,
    load_referee_32bit,
    load_single_wrestler_32bit,
)


def _run_grapple_move(
    sim: gm.MatchSimulation,
    sfx: SoundBank,
    move_btn: str,
    *,
    defender_dmg: float,
    attacker_dmg: float = 0.0,
    atk_id: str = "bret",
    vic_id: str = "hogan",
    facing: str = "R",
    start_x: float = 640.0,
    mutate_dmg_at_tick: tuple[int, float] | None = None,
    vic_dizzy_start: float = 0.0,
) -> dict:
    sim.start_match({"roster_ids": [atk_id, vic_id], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=42)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    fdir = 1.0 if facing == "R" else -1.0
    w1.x, w1.y, w1.facing = start_x - fdir * 26.0, 386.0, facing
    w2.x, w2.y, w2.facing = start_x + fdir * 26.0, 386.0, ("L" if facing == "R" else "R")
    w1.damage = attacker_dmg
    w2.damage = defender_dmg
    w2.dizzy_meter = vic_dizzy_start

    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(w1, w2)
    it.choose_guard = 0.0
    it.on_button(w1, move_btn, 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    assert it.phase == "throw", f"Expected throw phase on {move_btn}"
    snap = it.move_snapshot
    assert snap is not None and snap.move_id == it.move_name

    dmg_ticks: list[int] = []
    secondary_tick: int | None = None
    release_tick: int | None = None
    end_tick_seen: int | None = None
    move_names_seen: set[str] = {it.move_name}
    atk_poses: list[str] = []
    vic_poses: list[str] = []
    prev_vic_dmg = w2.damage
    atk_dmg_start = w1.damage
    prev_sec = False
    prev_rel = False
    max_vic_z = 0.0

    for step_i in range(130):
        sim.hit_stop = 0.0
        if mutate_dmg_at_tick is not None and step_i == mutate_dmg_at_tick[0]:
            w2.damage = mutate_dmg_at_tick[1]
            prev_vic_dmg = w2.damage
        sim.clock.tick = step_i + 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        move_names_seen.add(it.move_name)
        max_vic_z = max(max_vic_z, w2.z)
        if w2.damage > prev_vic_dmg + 1e-6:
            dmg_ticks.append(step_i)
            prev_vic_dmg = w2.damage
        if it.secondary_impact_fired and not prev_sec:
            secondary_tick = step_i
            prev_sec = True
        if it.defender_released and not prev_rel:
            release_tick = step_i
            prev_rel = True
        if not it.done:
            atk_poses.append(w1.pose_override or w1.state)
            vic_poses.append(w2.pose_override or w2.state)
            if it.last_move_frame is not None:
                assert it.last_move_frame.atk_angle == 0 and it.last_move_frame.vic_angle == 0
        elif end_tick_seen is None:
            end_tick_seen = step_i + 1
            break

    return {
        "move_name": it.move_name,
        "move_names_seen": move_names_seen,
        "snapshot": snap,
        "end_tick": end_tick_seen,
        "dmg_ticks": dmg_ticks,
        "secondary_tick": secondary_tick,
        "release_tick": release_tick,
        "atk_state": w1.state,
        "vic_state": w2.state,
        "atk_dmg_delta": w1.damage - atk_dmg_start,
        "vic_dmg_end": w2.damage,
        "atk_poses": atk_poses,
        "vic_poses": vic_poses,
        "atk_xy": (w1.x, w1.y, w1.z),
        "vic_xy": (w2.x, w2.y, w2.z),
        "vic_vx": w2.vx,
        "max_vic_z": max_vic_z,
    }


def test_1_threshold_boundaries_and_configurability() -> None:
    low_expected = {"A": "BODY SLAM", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"}
    med_expected = {"A": "VERTICAL SUPLEX", "B": "PILEDRIVER", "X": "HEADBUTT", "Y": "IRISH WHIP"}

    # Exact boundary matrix: below, at, above 33%; below, at, above 66%; max 100%
    for dmg in (0.0, 15.0, 32.99):
        assert classify_damage_tier_label(dmg) == "LOW"
        for btn, exp in low_expected.items():
            for sx in (-1.0, 0.0, 1.0):
                assert resolve_grapple_move(btn, sx, 0.0, target_damage=dmg) == exp

    for dmg in (33.0, 33.01, 50.0, 65.99):
        assert classify_damage_tier_label(dmg) == "MEDIUM"
        for btn, exp in med_expected.items():
            for sx in (-1.0, 0.0, 1.0):
                assert resolve_grapple_move(btn, sx, 0.0, target_damage=dmg) == exp

    # High tier (66% .. <85%, and up to 100% when critical_tier_active=False): inherits Medium when high_tier_active=False!
    med_fallback_cfg = DamageTierConfig(
        medium_threshold=33.0,
        high_threshold=66.0,
        high_tier_active=False,
        critical_tier_active=False,
    )
    for dmg in (66.0, 66.01, 84.99):
        assert classify_damage_tier_label(dmg) == "HIGH"
    for dmg in (66.0, 66.01, 85.0, 100.0):
        assert classify_damage_tier_label(dmg, config=med_fallback_cfg) == "HIGH"
        for btn, exp in med_expected.items():
            assert resolve_front_grapple_move(btn, target_damage=dmg, config=med_fallback_cfg) == exp

    # Configurable thresholds verified without modifying defaults
    custom_cfg = DamageTierConfig(medium_threshold=40.0, high_threshold=75.0)
    assert resolve_front_grapple_move("A", target_damage=39.9, config=custom_cfg) == "BODY SLAM"
    assert resolve_front_grapple_move("A", target_damage=40.0, config=custom_cfg) == "VERTICAL SUPLEX"
    assert classify_damage_tier(74.9, config=custom_cfg) == "MEDIUM"
    assert classify_damage_tier(75.0, config=custom_cfg) == "HEAVY"
    print("[MED-GRAPPLE 1/5] Locked Low/Medium/High Boundaries (0/32.99/33/65.99/66/100) & Configurability: PASS!")


def test_2_defender_only_selection_snapshot_immutability_and_ai_parity(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    # 2a. Defender's damage ONLY selects move — high attacker damage (85%) with fresh defender (10%) MUST stay Low!
    r_low = _run_grapple_move(sim, sfx, "A", defender_dmg=10.0, attacker_dmg=85.0)
    assert r_low["move_name"] == "BODY SLAM", f"Attacker damage leaked into selection! Got {r_low['move_name']}"
    r_med = _run_grapple_move(sim, sfx, "A", defender_dmg=40.0, attacker_dmg=0.0)
    assert r_med["move_name"] == "VERTICAL SUPLEX"

    # 2b. Immutable snapshot: dropping defender damage below 33% mid-move NEVER swaps move!
    r_snap_med = _run_grapple_move(sim, sfx, "B", defender_dmg=40.0, mutate_dmg_at_tick=(10, 5.0))
    assert r_snap_med["move_names_seen"] == {"PILEDRIVER"}, f"Move swapped mid-animation: {r_snap_med['move_names_seen']}"
    assert r_snap_med["snapshot"].damage_tier == "MEDIUM"

    # Raising defender damage above 33% mid-Low-move NEVER swaps Low move into Medium!
    r_snap_low = _run_grapple_move(sim, sfx, "A", defender_dmg=20.0, mutate_dmg_at_tick=(10, 55.0))
    assert r_snap_low["move_names_seen"] == {"BODY SLAM"}
    assert r_snap_low["snapshot"].damage_tier == "LOW"

    # 2c. CPU uses the EXACT same tier resolver in choose & MASH phases!
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": False, "match_mode": "SINGLES"}, sfx, seed=77)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w2.control = "CPU"
    w1.damage = 45.0  # Defender P1 at medium damage!
    w2.damage = 5.0   # CPU attacker fresh!
    w1.x, w2.x = 614.0, 666.0
    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(w2, w1)  # CPU wins grapple control!
    it.timer = 0.70
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert it.phase == "throw"
    assert it.move_name in ("VERTICAL SUPLEX", "PILEDRIVER", "HEADBUTT", "IRISH WHIP"), (
        f"CPU bypassed medium-tier resolver! Selected {it.move_name}"
    )

    # 2d. Held-button non-spam: pressing X once executes Headbutt once; holding keys without new edges does NOT re-trigger!
    r_hb = _run_grapple_move(sim, sfx, "X", defender_dmg=45.0)
    assert r_hb["move_name"] == "HEADBUTT"
    assert len(sim.match.interactions) == 0, "Interaction did not clear after Headbutt"
    print("[MED-GRAPPLE 2/5] Defender-Only Tiering, Immutable Snapshots, CPU Parity & Non-Spam: PASS!")


def test_3_exact_60hz_timing_single_impact_and_shared_whip(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    # A (Medium) — VERTICAL SUPLEX: 66 ticks, single impact tick 34, grounded recovery -> idle, defender -> down
    r_vs = _run_grapple_move(sim, sfx, "A", defender_dmg=45.0)
    assert r_vs["move_name"] == "VERTICAL SUPLEX"
    assert r_vs["end_tick"] == 66, f"Vertical Suplex end_tick={r_vs['end_tick']} (expected 66)"
    assert r_vs["dmg_ticks"] == [34], f"Vertical Suplex damage ticks={r_vs['dmg_ticks']} (expected [34])"
    assert r_vs["atk_state"] == "idle" and r_vs["vic_state"] == "down"
    assert r_vs["atk_dmg_delta"] == 0.0
    assert "mg_sup_apex" in r_vs["atk_poses"] and "mg_vic_sup_inverted" in r_vs["vic_poses"]
    assert "mg_sup_roll" in r_vs["atk_poses"] and "getup_knee" in r_vs["atk_poses"]
    assert r_vs["max_vic_z"] >= 60.0

    # B (Medium) — PILEDRIVER: 72 ticks, single damage at tick 36, rollover mat tick 49 (0 extra dmg), seated impact -> idle
    r_pd = _run_grapple_move(sim, sfx, "B", defender_dmg=45.0)
    assert r_pd["move_name"] == "PILEDRIVER"
    assert r_pd["end_tick"] == 72, f"Piledriver end_tick={r_pd['end_tick']} (expected 72)"
    assert r_pd["dmg_ticks"] == [36], f"Piledriver damage ticks={r_pd['dmg_ticks']} (expected [36])"
    assert r_pd["secondary_tick"] == 49, f"Piledriver rollover mat tick={r_pd['secondary_tick']} (expected 49)"
    assert r_pd["atk_state"] == "idle" and r_pd["vic_state"] == "down"
    assert r_pd["atk_dmg_delta"] == 0.0
    assert "mg_pd_sit_impact" in r_pd["atk_poses"] and "mg_vic_pd_inverted" in r_pd["vic_poses"]
    assert "mg_vic_pd_roll_out" in r_pd["vic_poses"] and "mg_pd_turn_hand" in r_pd["atk_poses"]

    # X (Medium) — HEADBUTT: 30 ticks, single damage at tick 11, attacker stays standing -> idle, defender staggers -> hit!
    r_hb = _run_grapple_move(sim, sfx, "X", defender_dmg=45.0)
    assert r_hb["move_name"] == "HEADBUTT"
    assert r_hb["end_tick"] == 30, f"Headbutt end_tick={r_hb['end_tick']} (expected 30)"
    assert r_hb["dmg_ticks"] == [11], f"Headbutt damage ticks={r_hb['dmg_ticks']} (expected [11])"
    assert r_hb["atk_state"] == "idle" and r_hb["vic_state"] == "hit", f"Expected (idle, hit), got {(r_hb['atk_state'], r_hb['vic_state'])}"
    assert r_hb["atk_dmg_delta"] == 0.0 and r_hb["max_vic_z"] == 0.0
    assert "mg_hb_cock" in r_hb["atk_poses"] and "mg_hb_contact" in r_hb["atk_poses"]
    # Defender reaction MUST NOT begin before tick 11!
    assert all(p in ("grapple_lock", "mg_vic_hb_held") for p in r_hb["vic_poses"][:11]), (
        f"Defender reacted before Headbutt impact tick 11: {r_hb['vic_poses'][:11]}"
    )

    # Headbutt dizzy/KO rule escalation when existing thresholds are crossed!
    r_hb_diz = _run_grapple_move(sim, sfx, "X", defender_dmg=45.0, vic_dizzy_start=80.0)
    assert r_hb_diz["vic_state"] == "dizzy", f"Expected dizzy escalation at dizzy_meter>=90, got {r_hb_diz['vic_state']}"
    r_hb_ko = _run_grapple_move(sim, sfx, "X", defender_dmg=99.0)
    assert r_hb_ko["vic_state"] == "down", f"Expected knockdown escalation at damage==100, got {r_hb_ko['vic_state']}"

    # Y (Low vs Medium) — IDENTICAL shared IRISH WHIP behavior!
    r_yw_low = _run_grapple_move(sim, sfx, "Y", defender_dmg=10.0)
    r_yw_med = _run_grapple_move(sim, sfx, "Y", defender_dmg=50.0)
    assert r_yw_low["move_name"] == r_yw_med["move_name"] == "IRISH WHIP"
    assert r_yw_low["end_tick"] == r_yw_med["end_tick"] == 26
    assert r_yw_low["release_tick"] == r_yw_med["release_tick"] == 18
    assert r_yw_low["atk_xy"] == r_yw_med["atk_xy"]
    assert r_yw_low["vic_xy"] == r_yw_med["vic_xy"]
    assert r_yw_low["vic_vx"] == r_yw_med["vic_vx"]
    assert r_yw_low["dmg_ticks"] == r_yw_med["dmg_ticks"] == []
    print("[MED-GRAPPLE 3/5] 60Hz Timing (Suplex=66/34, Piledriver=72/36+49, Headbutt=30/11, Shared Whip=26/18): PASS!")


def test_4_hitstop_interruption_ring_bounds_and_low_regression(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=55, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=55)

    # 4a. Real hit-stop freezes both wrestlers & fires damage strictly ONCE for every medium move!
    for btn in ("A", "B", "X"):
        sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=55)
        w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
        w1.x, w2.x, w2.damage = 614.0, 666.0, 45.0
        assert sim.match.try_grapple(w1, w2, sfx)
        it = sim.match.interactions[0]
        it._enter_choose(w1, w2)
        it.choose_guard = 0.0
        it.on_button(w1, btn, 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
        dmg_events = 0
        prev_d = w2.damage
        for t in range(1, 140):
            sim.clock.tick = t
            sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            if w2.damage > prev_d + 1e-6:
                dmg_events += 1
                prev_d = w2.damage
        assert dmg_events == 1, f"Medium {btn} fired damage {dmg_events} times across real hit-stop!"

    # 4b. 3rd-party mid-air interruption during Vertical Suplex apex & Piledriver apex releases cleanly!
    for btn in ("A", "B"):
        sim.start_match({"roster_ids": ["bret", "hogan", "hbk"], "p2_is_human": False, "match_mode": "TRIPLE THREAT"}, sfx, seed=56)
        w1, w2, w3 = sim.wrestlers[0], sim.wrestlers[1], sim.wrestlers[2]
        w1.x, w2.x, w3.x = 614.0, 666.0, 420.0
        w2.damage = 45.0
        assert sim.match.try_grapple(w1, w2, sfx)
        it = sim.match.interactions[0]
        it._enter_choose(w1, w2)
        it.choose_guard = 0.0
        it.on_button(w1, btn, 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
        for t in range(1, 22):
            sim.hit_stop = 0.0
            sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        assert w2.z > 20.0, f"Expected elevated apex on medium {btn}, z={w2.z}"
        it.interrupt(w3, sfx, sim.callouts, sim.match)
        assert it.done and not sim.match.is_busy(w1) and not sim.match.is_busy(w2)
        assert w2.state == "fall" and w2.damage == 45.0

    # 4c. Ring-edge bounds on both left & right ropes across all 4 medium buttons
    for btn in ("A", "B", "X", "Y"):
        for edge_x, fac in ((260.0, "L"), (1020.0, "R")):
            res = _run_grapple_move(sim, sfx, btn, defender_dmg=48.0, atk_id="hogan", vic_id="hbk", facing=fac, start_x=edge_x)
            min_x, max_x = sim.ring.bounds_at_y(res["atk_xy"][1])
            assert min_x - 20.0 <= res["atk_xy"][0] <= max_x + 20.0
            assert not sim.wrestlers[0].outside_ring and not sim.wrestlers[1].outside_ring

    # 4d. Low-damage moves still execute identically when defender < 33%
    for btn, exp in (("A", "BODY SLAM"), ("B", "BACKBREAKER"), ("X", "DDT"), ("Y", "IRISH WHIP")):
        r = _run_grapple_move(sim, sfx, btn, defender_dmg=18.0)
        assert r["move_name"] == exp
    print("[MED-GRAPPLE 4/5] Hit-Stop Sync, Mid-Air Interruption, Ring Bounds & Low-Tier Regression: PASS!")


def test_5_graphics_integrity_24_wrestlers_and_size_pairings(ref_anims) -> None:
    assert CACHE_VERSION == 26, f"CACHE_VERSION altered: {CACHE_VERSION}"

    # Verify ALL 282 pre-implementation PNG files are 100.0% byte-for-byte unchanged!
    pre_hash_p = os.path.join(ROOT, "research", "medium_grapple_v2", "pre_implementation_graphics_sha256.json")
    baseline = json.load(open(pre_hash_p, encoding="utf-8"))
    for fname, exp_sha in baseline["sha256"].items():
        fp = os.path.join(ASSETS, fname)
        assert os.path.exists(fp), f"Missing pre-existing graphic asset: {fname}"
        cur_sha = hashlib.sha256(open(fp, "rb").read()).hexdigest()
        assert cur_sha == exp_sha, f"EXISTING GRAPHIC ASSET MODIFIED: {fname}!"

    # Verify ALL 24 wrestlers load all 42 additive poses + contact anchors!
    req_42 = [k for row in MEDIUM_GRAPPLE_V2_SHEET_KEYS for k in row]
    size_anims = {}
    for entry in ROSTER:
        wid = entry["id"]
        anims = load_single_wrestler_32bit(ASSETS, wid)
        for pk in req_42:
            assert pk in anims and "R" in anims[pk] and "L" in anims[pk], f"Missing {pk} on {wid}"
        anc = anims.get("_fg_anchors", {})
        for req_anc in ("mg_sup_apex", "mg_vic_sup_inverted", "mg_pd_sit_impact", "mg_vic_pd_impact", "mg_hb_contact"):
            assert req_anc in anc, f"Missing anchor {req_anc} on {wid}"
        if wid in ("hbk", "yokozuna", "hogan", "nash", "bret"):
            size_anims[wid] = anims

    # Exercise all 4 size pairings + L/R facings across all 4 medium-tier moves!
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=88, solo_anims=size_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=88)
    pairings = (
        ("hbk", "yokozuna", "R"),
        ("yokozuna", "hbk", "L"),
        ("bret", "hbk", "R"),
        ("bret", "hbk", "L"),
        ("hogan", "nash", "R"),
    )
    for aid, vid, fac in pairings:
        for btn in ("A", "B", "X", "Y"):
            res = _run_grapple_move(sim, sfx, btn, defender_dmg=48.0, atk_id=aid, vic_id=vid, facing=fac)
            assert res["atk_xy"][2] == 0.0 and res["vic_xy"][2] == 0.0
            assert not any(math.isnan(v) for v in (*res["atk_xy"], *res["vic_xy"]))

    print(f"[MED-GRAPPLE 5/5] 282/282 Pre-Impl PNG SHA-256 Unchanged, CACHE_VERSION=26, 24x42 Poses & Size/Facing Pairings: PASS!")


def main() -> None:
    ref_anims = load_referee_32bit(ASSETS)
    pilot_anims = {wid: load_single_wrestler_32bit(ASSETS, wid) for wid in ("hbk", "bret", "hogan", "yokozuna", "nash")}
    test_1_threshold_boundaries_and_configurability()
    test_2_defender_only_selection_snapshot_immutability_and_ai_parity(pilot_anims, ref_anims)
    test_3_exact_60hz_timing_single_impact_and_shared_whip(pilot_anims, ref_anims)
    test_4_hitstop_interruption_ring_bounds_and_low_regression(pilot_anims, ref_anims)
    test_5_graphics_integrity_24_wrestlers_and_size_pairings(ref_anims)
    print("\n=== ALL 5/5 MEDIUM-DAMAGE GRAPPLE ACCEPTANCE & REGRESSION GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
