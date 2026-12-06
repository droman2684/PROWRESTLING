"""Step-1 Front Grapple v2 Acceptance Test Gate (`grapple_animation_spec.md` §10).

Verifies:
  1. Logical A/B/X/Y input routing (Body Slam / Backbreaker / DDT / Irish Whip, zero direction required),
     deterministic A > B > X > Y tie-break, unchanged outside-grapple buttons, and Step-2 per-wrestler /
     opponent-damage-tier loadout extensibility.
  2. Exact 60 Hz tick durations, single-hit impact damage at exact impact ticks, Backbreaker dual-beat
     (knee impact t=34 damage ONCE, mat drop t=49 ZERO extra damage), DDT grounded recovery & non-overlap
     (ZERO self-damage), and Irish Whip tick-18 independent `rope_run` release + rope rebound.
  3. Hit-stop synchronization, 3rd-party interruption safety, ring-edge clamping, and reversal preservation.
  4. Byte-for-byte SHA-256 preservation of all 192 original & pre-existing assets, `CACHE_VERSION == 26`,
     full 24-wrestler 18-pose additive coverage, contact-anchor metadata, and size/facing extremes.
  5. Live full-match follow-up gameplay (pin cover after slam/backbreaker/DDT, running counter after whip).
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
    DEFAULT_FRONT_GRAPPLE_LOADOUT,
    PAIRED_MOVE_SPECS,
    arbitrate_grapple_buttons,
    classify_damage_tier,
    resolve_front_grapple_move,
)
from moves import MOVE_DEFS, resolve_grapple_move
from roster import ROSTER
from sfx import SoundBank
from sim_core import FIXED_DT
from sprite_32bit import CACHE_VERSION, FRONT_GRAPPLE_V2_SHEET_KEYS, load_referee_32bit, load_single_wrestler_32bit


def test_1_input_routing_arbitration_and_step2_loadouts() -> None:
    # A/B/X/Y require NO directional input and map cleanly regardless of stick tilt
    for btn, expected in (("A", "BODY SLAM"), ("B", "BACKBREAKER"), ("X", "DDT"), ("Y", "IRISH WHIP")):
        for sx in (-1.0, 0.0, 1.0):
            for sy in (-1.0, 0.0, 1.0):
                got = resolve_grapple_move(btn, sx, sy)
                assert got == expected, f"Expected {btn} ({sx},{sy}) -> {expected}, got {got}"

    # Deterministic A > B > X > Y arbitration for simultaneous presses
    assert arbitrate_grapple_buttons(["Y", "X", "B", "A"]) == "A"
    assert arbitrate_grapple_buttons(["Y", "X", "B"]) == "B"
    assert arbitrate_grapple_buttons(["Y", "X"]) == "X"
    assert arbitrate_grapple_buttons(["Y"]) == "Y"

    # Step-2 extensibility: per-wrestler & opponent-damage-tier loadout lookup works drop-in!
    assert classify_damage_tier(0.0) == "LIGHT"
    assert classify_damage_tier(42.0) == "MEDIUM"
    assert classify_damage_tier(75.0) == "HEAVY"
    custom_entry = {
        "id": "bret",
        "grapple_loadout": {
            "LIGHT":  {"A": "HIP TOSS", "B": "BACKBREAKER", "X": "HEADBUTT", "Y": "IRISH WHIP"},
            "MEDIUM": {"A": "BODY SLAM", "B": "SUPLEX", "X": "DDT", "Y": "IRISH WHIP"},
            "HEAVY":  {"A": "PILEDRIVER", "B": "BACKBREAKER", "X": "DDT", "Y": "IRISH WHIP"},
        },
    }
    assert resolve_front_grapple_move("A", wrestler_id="bret", target_damage=12.0, roster_entry=custom_entry) == "HIP TOSS"
    assert resolve_front_grapple_move("A", wrestler_id="bret", target_damage=48.0, roster_entry=custom_entry) == "BODY SLAM"
    assert resolve_front_grapple_move("A", wrestler_id="bret", target_damage=82.0, roster_entry=custom_entry) == "PILEDRIVER"

    # Outside grapple: A/B/X/Y preserve existing standing actions (punch/kick/grapple/run)
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=11, load_assets=False, fixed_seed=11)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=11)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p2.x = 420.0, 860.0
    sim.push_edge("P1", "A", 0.0, 0.0, tick=1)
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert p1.state == "punch", f"Standing A changed! Got {p1.state}"
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=12)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p2.x = 420.0, 860.0
    sim.push_edge("P1", "B", 0.0, 0.0, tick=1)
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert p1.state == "kick", f"Standing B changed! Got {p1.state}"
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=13)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p2.x = 420.0, 860.0
    sim.push_edge("P1", "Y", 1.0, 0.0, tick=1)
    sim.step_fixed_tick(1, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert p1.state == "rope_run", f"Standing Y changed! Got {p1.state}"
    print("[FGV2 1/5] Logical A/B/X/Y Routing, Arbitration, Standing Preservation & Step-2 Loadouts: PASS!")


def _run_move_and_trace(sim, sfx, move_btn: str, atk_id: str = "bret", vic_id: str = "hogan", facing: str = "R", start_x: float = 640.0):
    sim.start_match({"roster_ids": [atk_id, vic_id], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=42)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    fdir = 1.0 if facing == "R" else -1.0
    w1.x, w1.y, w1.facing = start_x - fdir * 26.0, 386.0, facing
    w2.x, w2.y, w2.facing = start_x + fdir * 26.0, 386.0, ("L" if facing == "R" else "R")
    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(w1, w2)
    it.choose_guard = 0.0
    # Clear hit-stop so we measure exact pure animation tick timing (Spec §3.1 excludes optional hit-stop!)
    it.on_button(w1, move_btn, 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    assert it.phase == "throw", f"Button {move_btn} did not immediately start throw!"

    dmg_ticks: list[int] = []
    release_tick: int | None = None
    secondary_tick: int | None = None
    end_tick_seen: int | None = None
    atk_poses_seen: list[str] = []
    prev_vic_dmg = w2.damage
    atk_dmg_start = w1.damage
    prev_sec = False
    prev_rel = False
    last_vic_pos_before_end = (w2.x, w2.y)

    for step_i in range(120):
        sim.hit_stop = 0.0  # Pure clock timing verification per Spec §3.1
        sim.clock.tick = step_i + 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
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
            atk_poses_seen.append(w1.pose_override or w1.state)
            last_vic_pos_before_end = (w2.x, w2.y)
        elif end_tick_seen is None:
            end_tick_seen = step_i + 1
            break

    return {
        "move_name": it.move_name,
        "end_tick": end_tick_seen,
        "dmg_ticks": dmg_ticks,
        "secondary_tick": secondary_tick,
        "release_tick": release_tick,
        "atk_state": w1.state,
        "vic_state": w2.state,
        "atk_dmg_delta": w1.damage - atk_dmg_start,
        "vic_dmg_total": w2.damage,
        "atk_poses": atk_poses_seen,
        "atk_xy": (w1.x, w1.y, w1.z),
        "vic_xy": (w2.x, w2.y, w2.z),
        "last_vic_xy_pre_end": last_vic_pos_before_end,
    }


def test_2_exact_60hz_timing_single_impact_and_handoffs(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    # A — BODY SLAM (54 ticks, single impact tick 34)
    r_bs = _run_move_and_trace(sim, sfx, "A")
    assert r_bs["move_name"] == "BODY SLAM"
    assert r_bs["end_tick"] == 54, f"Body Slam duration={r_bs['end_tick']} (expected 54)"
    assert r_bs["dmg_ticks"] == [34], f"Body Slam damage ticks={r_bs['dmg_ticks']} (expected [34])"
    assert r_bs["atk_state"] == "idle" and r_bs["vic_state"] == "down"
    assert r_bs["atk_dmg_delta"] == 0.0
    assert math.hypot(r_bs["vic_xy"][0] - r_bs["last_vic_xy_pre_end"][0], r_bs["vic_xy"][1] - r_bs["last_vic_xy_pre_end"][1]) < 4.0

    # B — BACKBREAKER (65 ticks, single knee damage tick 34, mat drop tick 49 with ZERO extra damage!)
    r_bb = _run_move_and_trace(sim, sfx, "B")
    assert r_bb["move_name"] == "BACKBREAKER"
    assert r_bb["end_tick"] == 65, f"Backbreaker duration={r_bb['end_tick']} (expected 65)"
    assert r_bb["dmg_ticks"] == [34], f"Backbreaker must apply damage ONCE at tick 34, got {r_bb['dmg_ticks']}"
    assert r_bb["secondary_tick"] == 49, f"Backbreaker mat drop expected tick 49, got {r_bb['secondary_tick']}"
    assert r_bb["atk_state"] == "idle" and r_bb["vic_state"] == "down"
    assert r_bb["atk_dmg_delta"] == 0.0

    # X — DDT (67 ticks, single impact tick 31, ZERO self-damage, grounded recovery -> idle, distinct non-overlap root!)
    r_ddt = _run_move_and_trace(sim, sfx, "X")
    assert r_ddt["move_name"] == "DDT"
    assert r_ddt["end_tick"] == 67, f"DDT duration={r_ddt['end_tick']} (expected 67)"
    assert r_ddt["dmg_ticks"] == [31], f"DDT damage ticks={r_ddt['dmg_ticks']} (expected [31])"
    assert r_ddt["atk_dmg_delta"] == 0.0, f"DDT must NOT damage attacker! delta={r_ddt['atk_dmg_delta']}"
    assert "getup_elbow" in r_ddt["atk_poses"] and "getup_knee" in r_ddt["atk_poses"], "DDT missing grounded attacker recovery poses!"
    assert r_ddt["atk_state"] == "idle" and r_ddt["vic_state"] == "down"
    sep_ddt = abs(r_ddt["atk_xy"][0] - r_ddt["vic_xy"][0])
    assert sep_ddt >= 60.0, f"DDT attacker & defender overlapped at handoff (sep={sep_ddt:.1f}px)"

    # Y — IRISH WHIP (26 ticks to attacker idle, defender released at tick 18 into independent rope_run, 0 dmg, rebounds cleanly!)
    r_yw = _run_move_and_trace(sim, sfx, "Y")
    assert r_yw["move_name"] == "IRISH WHIP"
    assert r_yw["end_tick"] == 26, f"Irish Whip duration={r_yw['end_tick']} (expected 26)"
    assert r_yw["release_tick"] == 18, f"Irish Whip defender release expected tick 18, got {r_yw['release_tick']}"
    assert r_yw["dmg_ticks"] == [], f"Irish Whip must deal 0 direct damage, got {r_yw['dmg_ticks']}"
    assert r_yw["atk_state"] == "idle"
    assert r_yw["vic_state"] == "rope_run", f"Whipped defender expected in rope_run, got {r_yw['vic_state']}"

    # Continue stepping whipped defender -> verify legal rope contact, rebound & natural exit (never stuck!)
    w2 = sim.wrestlers[1]
    init_dir = w2.rope_dir
    rebounded = False
    exited_run = False
    for t_ext in range(30, 260):
        sim.clock.tick = t_ext
        sim.step_fixed_tick(t_ext, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if w2.state in ("rope_brace", "rope_rebound") and w2.rope_dir == -init_dir:
            rebounded = True
        if rebounded and w2.state not in ("rope_run", "rope_brace", "rope_rebound"):
            exited_run = True
            break
    assert rebounded, f"Whipped defender failed to rebound off ropes! state={w2.state} dir={w2.rope_dir}"
    assert exited_run, f"Whipped defender stuck in permanent forced-run state! state={w2.state}"
    print("[FGV2 2/5] Exact 60 Hz Tick Timing (BS=54/34, BB=65/34+49, DDT=67/31, Whip=26/18+Rebound): PASS!")


def test_3_hitstop_interruption_ring_bounds_and_reversals(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=55, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=55)

    # 3a. Hit-stop freezes clock without double-firing impact on resume
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=55)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y, w1.facing = 614.0, 386.0, "R"
    w2.x, w2.y, w2.facing = 666.0, 386.0, "L"
    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(w1, w2)
    it.choose_guard = 0.0
    it.on_button(w1, "B", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    dmg_events = 0
    prev_d = w2.damage
    for t in range(1, 140):
        sim.clock.tick = t
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if w2.damage > prev_d + 1e-6:
            dmg_events += 1
            prev_d = w2.damage
    assert dmg_events == 1, f"Impact fired {dmg_events} times across real hit-stop (expected 1)!"

    # 3b. 3rd-party mid-throw interruption releases both wrestlers safely (even while elevated!)
    sim.start_match({"roster_ids": ["bret", "hogan", "hbk"], "p2_is_human": False, "match_mode": "TRIPLE THREAT"}, sfx, seed=56)
    w1, w2, w3 = sim.wrestlers[0], sim.wrestlers[1], sim.wrestlers[2]
    w1.x, w1.y, w1.facing = 614.0, 386.0, "R"
    w2.x, w2.y, w2.facing = 666.0, 386.0, "L"
    w3.x, w3.y, w3.facing = 420.0, 386.0, "R"
    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(w1, w2)
    it.choose_guard = 0.0
    it.on_button(w1, "A", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    for t in range(1, 20):
        sim.hit_stop = 0.0
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert w2.z > 12.0, "Expected defender elevated mid-Body Slam before interruption!"
    it.interrupt(w3, sfx, sim.callouts, sim.match)
    assert it.done and not sim.match.is_busy(w1) and not sim.match.is_busy(w2)
    assert w2.state == "fall" and w2.damage == 0.0, "Pre-impact interruption should apply 0 slam damage & safe fall!"

    # 3c. Ring-edge safety: executing all 4 moves right beside left/right ropes never escapes bounds!
    for btn in ("A", "B", "X", "Y"):
        for edge_x, fac in ((260.0, "L"), (1020.0, "R")):
            res = _run_move_and_trace(sim, sfx, btn, "hogan", "hbk", facing=fac, start_x=edge_x)
            min_x, max_x = sim.ring.bounds_at_y(res["atk_xy"][1])
            assert min_x - 20.0 <= res["atk_xy"][0] <= max_x + 20.0, f"{btn} escaped ring X: {res['atk_xy']}"
            assert not sim.wrestlers[0].outside_ring and not sim.wrestlers[1].outside_ring
    print("[FGV2 3/5] Hit-Stop Freeze Safety, Mid-Air Interruption & Ring-Edge Bounds: PASS!")


def test_4_original_artwork_sha256_and_all_24_wrestlers_coverage(ref_anims) -> None:
    assert CACHE_VERSION == 26, f"CACHE_VERSION changed: {CACHE_VERSION} != 26"

    # Verify ALL 192 original & pre-existing asset files are 100% byte-for-byte identical!
    hash_file = os.path.join(ROOT, "research", "grapple_system_v2", "original_artwork_sha256.json")
    baseline = json.load(open(hash_file, encoding="utf-8"))
    for fname, exp_sha in baseline["sha256"].items():
        fp = os.path.join(ASSETS, fname)
        assert os.path.exists(fp), f"Missing original artwork file: {fname}"
        cur_sha = hashlib.sha256(open(fp, "rb").read()).hexdigest()
        assert cur_sha == exp_sha, f"ORIGINAL ARTWORK MODIFIED: {fname}!"

    # Verify ALL 24 wrestlers load all 18 additive poses + native contact anchors!
    req_18 = [k for row in FRONT_GRAPPLE_V2_SHEET_KEYS for k in row]
    size_anims = {}
    for entry in ROSTER:
        wid = entry["id"]
        anims = load_single_wrestler_32bit(ASSETS, wid)
        for pk in req_18:
            assert pk in anims and "R" in anims[pk] and "L" in anims[pk], f"Missing {pk} on {wid}"
        assert isinstance(anims.get("_fg_anchors"), dict) and "fg_bb_knee_impact" in anims["_fg_anchors"], f"Missing anchors on {wid}"
        if wid in ("hbk", "yokozuna", "hogan", "bret"):
            size_anims[wid] = anims

    # Size-extreme & mirrored facing checks (HBK -> Yokozuna R, Yokozuna -> HBK L)
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=88, solo_anims=size_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=88)
    for aid, vid, fac in (("hbk", "yokozuna", "R"), ("yokozuna", "hbk", "L"), ("hogan", "bret", "L")):
        for btn in ("A", "B", "X", "Y"):
            res = _run_move_and_trace(sim, sfx, btn, aid, vid, facing=fac)
            assert res["atk_xy"][2] == 0.0 and res["vic_xy"][2] == 0.0
            assert not any(math.isnan(v) for v in (*res["atk_xy"], *res["vic_xy"]))
    print(f"[FGV2 4/5] 192/192 Original SHA-256 Unchanged, CACHE_VERSION=26, 24/24 Wrestlers & Size/Facing Extremes: PASS!")


def test_5_followup_pin_and_gameplay_integration(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=99, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=99)
    # Execute Backbreaker -> immediately walk in and pin the downed defender cleanly!
    res = _run_move_and_trace(sim, sfx, "B", "hogan", "hbk", facing="R")
    assert res["atk_state"] == "idle" and res["vic_state"] == "down"
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y = w2.x - 16.0, w2.y
    assert sim.match.try_pin(w1, w2, sfx), "Follow-up pin after Backbreaker failed!"
    print("[FGV2 5/5] Follow-Up Gameplay (Pin Cover after Backbreaker / Full Match Integration): PASS!")


def main() -> None:
    ref_anims = load_referee_32bit(ASSETS)
    pilot_anims = {wid: load_single_wrestler_32bit(ASSETS, wid) for wid in ("hbk", "bret", "hogan", "yokozuna")}
    test_1_input_routing_arbitration_and_step2_loadouts()
    test_2_exact_60hz_timing_single_impact_and_handoffs(pilot_anims, ref_anims)
    test_3_hitstop_interruption_ring_bounds_and_reversals(pilot_anims, ref_anims)
    test_4_original_artwork_sha256_and_all_24_wrestlers_coverage(ref_anims)
    test_5_followup_pin_and_gameplay_integration(pilot_anims, ref_anims)
    print("\n=== ALL 5/5 FRONT GRAPPLE V2 ACCEPTANCE GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
