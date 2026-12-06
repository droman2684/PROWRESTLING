"""Automated gate for 3D Exhibition 2v2 Tag Team Match & Bam Bam Bigelow (15th Live 3D Legend):
  1. Bam Bam Bigelow live 3D rig, pose set, roster profile, entrance profile, and finisher wiring.
  2. 2v2 Tag Team 4-wrestler setup (clone-free live 3D partners, legal vs apron roles, corner positions).
  3. Live E ('RING') Hot Tag swap near own corner (control transfer, legal/apron flip, hot_tag_timer,
     facing-angle sync, and guard against accidental ringside exit when far from corner).
  4. Partner pin-break run-in & live 3D apron reach pose in sim_bridge.
  5. 2v2 Duo Ring Entrances (2 teams x 2 wrestlers = 4 live rigs, combined-weight chyron, bell handoff).
  6. 6-card Match Type menu, 4-wrestler Partner Picker UI, and Tag Team HUD + Apron Bars smoke test.
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import numpy as np
import pygame


def test_bambam_live_3d_legend() -> None:
    import roster
    from render3d import entrance3d, live_rig

    three_d = roster.three_d_ids()
    assert "bambam" in three_d, f"bambam missing from three_d_ids(): {three_d}"
    assert len(three_d) >= 15, f"Expected at least 15 live 3D legends, got {len(three_d)}"

    entry = roster.ROSTER_BY_ID["bambam"]
    assert entry["name"] == "BAM BAM BIGELOW"
    assert entry["finisher"] == "GREETINGS FROM ASBURY PARK"
    assert "bambam" in entrance3d.ENTRANCE_PROFILES

    rig = live_rig.LiveRig("bambam")
    assert rig.pos.shape[0] > 5000
    assert len(rig.names) >= 20
    print(f"[PASS] 1. Bam Bam Bigelow live 3D legend ({rig.pos.shape[0]} verts, {len(rig.names)} bones, {len(three_d)} total legends)")


def test_tag_team_4_wrestler_setup() -> None:
    import play3d
    import prototype as PR
    import roster

    PR.install()
    sim, _sfx = play3d.make_match(
        "hbk", "vader", seed=101, headless=True, mode="tag",
        p1_partner="jannetty", p2_partner="bambam",
    )
    assert sim.match_mode == "TAG TEAM"
    assert len(sim.wrestlers) == 4, f"Expected 4 wrestlers in Tag Team, got {len(sim.wrestlers)}"

    three_d = set(roster.three_d_ids())
    lids = [w.roster_id for w in sim.wrestlers]
    assert lids == ["hbk", "jannetty", "vader", "bambam"], f"Unexpected lineup: {lids}"
    assert len(set(lids)) == 4, "Tag Team must never spawn clones"
    assert set(lids).issubset(three_d), "All 4 tag wrestlers must be live 3D legends"

    t0_legal = [w for w in sim.wrestlers if w.team_id == 0 and w.is_legal]
    t0_apron = [w for w in sim.wrestlers if w.team_id == 0 and not w.is_legal]
    t1_legal = [w for w in sim.wrestlers if w.team_id == 1 and w.is_legal]
    t1_apron = [w for w in sim.wrestlers if w.team_id == 1 and not w.is_legal]
    assert len(t0_legal) == 1 and t0_legal[0].roster_id == "hbk" and t0_legal[0].control == "P1"
    assert len(t0_apron) == 1 and t0_apron[0].roster_id == "jannetty" and t0_apron[0].role == "apron"
    assert len(t1_legal) == 1 and t1_legal[0].roster_id == "vader" and t1_legal[0].control == "CPU"
    assert len(t1_apron) == 1 and t1_apron[0].roster_id == "bambam" and t1_apron[0].role == "apron"

    # Also test default auto-picked partners when omitted
    sim_auto, _ = play3d.make_match("hogan", "undertaker", seed=102, headless=True, mode="tag")
    auto_ids = [w.roster_id for w in sim_auto.wrestlers]
    assert len(auto_ids) == 4 and len(set(auto_ids)) == 4 and set(auto_ids).issubset(three_d)
    print(f"[PASS] 2. Tag Team 4-wrestler setup (explicit={lids}, auto={auto_ids})")


def test_hot_tag_swap_and_no_accidental_bail() -> None:
    import play3d
    import prototype as PR

    PR.install()
    sim, sfx = play3d.make_match(
        "hbk", "vader", seed=103, headless=True, mode="tag",
        p1_partner="jannetty", p2_partner="bambam",
    )
    hbk, jannetty, vader, bambam = sim.wrestlers

    # 1. Pressing E ('RING') far from own corner must NOT bail out to ringside!
    hbk.x, hbk.y = 580.0, 390.0
    sim.push_edge("P1", "RING")
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert hbk.outside_ring is False, "Pressing E mid-ring in 3D Tag Team must not bail to ringside"
    assert hbk.is_legal is True and jannetty.is_legal is False

    # 2. Bruise HBK (>= 70% damage), move near Team 0 apron partner, press E -> HOT TAG!
    hbk.damage = 78.0
    hbk.x = jannetty.x + 28.0
    hbk.y = jannetty.y + 18.0
    hbk.start_state("idle")
    sim.push_edge("P1", "RING")
    sim.step_fixed_tick(2, (0.0, 0.0, False), (0.0, 0.0, False), sfx)

    assert jannetty.is_legal is True and jannetty.role == "active", "Partner must become legal active wrestler"
    assert jannetty.control == "P1", "P1 human control must transfer to newly tagged-in partner"
    assert hbk.is_legal is False and hbk.role == "apron" and hbk.control == "CPU", "Outgoing wrestler moves to apron"
    assert jannetty.hot_tag_timer > 0.0, f"Expected HOT TAG boost when outgoing damage >= 70%, got {jannetty.hot_tag_timer}"
    assert np.isfinite(jannetty.free_facing) and np.isfinite(hbk.free_facing)
    print(f"[PASS] 3. Live E Hot Tag swap (HBK -> Jannetty, hot_tag_timer={jannetty.hot_tag_timer:.1f}s, no mid-ring bail)")


def test_apron_reach_pose_and_partner_save() -> None:
    import play3d
    import prototype as PR
    import roster
    from render3d import sim_bridge as SB
    from render3d.camera import CameraDirector

    PR.install()
    SB.LIVE_LEGENDS = set(roster.three_d_ids())
    sim, sfx = play3d.make_match(
        "hbk", "vader", seed=104, headless=True, mode="tag",
        p1_partner="jannetty", p2_partner="bambam",
    )
    hbk, jannetty, vader, bambam = sim.wrestlers

    # Move HBK close to Jannetty so apron partner leans & reaches over top rope
    hbk.x = jannetty.x + 65.0
    hbk.y = jannetty.y + 35.0
    cam = CameraDirector(aspect=16.0 / 9.0)
    cam.snap(SB.focus_points(sim))
    SB.scene(sim, cam.cam)
    items = SB.take_live()
    fighter_items = [it for it in items if it.get("legend") != "referee"]
    assert len(fighter_items) == 4, f"Expected 4 live 3D wrestler items, got {len(fighter_items)}"
    for it in items:
        assert np.all(np.isfinite(it["foot"])), f"Non-finite foot in {it['legend']}"
        ov = it.get("override") or {}
        if "joints" in ov and ov["joints"] is not None:
            for k, v in ov["joints"].items():
                assert np.all(np.isfinite(v)), f"Non-finite joint {k} in {it['legend']}"

    # Verify partner save run-in triggers on pin attempt
    hbk.damage = 85.0
    hbk.x, hbk.y = 540.0, 380.0
    vader.x, vader.y = 560.0, 380.0
    hbk.start_state("down")
    hbk.down_duration = 8.0
    jannetty.save_cooldown = 0.0
    jannetty.tag_cooldown = 0.0
    assert sim.match.try_pin(vader, hbk, sfx) is True
    save_seen = False
    for t in range(1, 200):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        pin_live = any(getattr(it, "kind", "") == "pin" and not getattr(it, "done", False) for it in sim.match.interactions)
        if not jannetty.is_legal and jannetty.role == "active" and jannetty.save_runin_timer > 0.0:
            save_seen = True
            break
        if not pin_live:
            break
    assert save_seen, "Apron partner should trigger save run-in (role='active', is_legal=False, save_runin_timer>0) during pin"
    print("[PASS] 4. Live 3D apron reach pose (4 finite rigs) & partner pin-save run-in")


def test_tag_duo_entrances() -> None:
    import play3d
    import prototype as PR
    from render3d import hud3d
    from render3d.entrance3d import ENTRANCE_DURATION_S, HANDOFF_DURATION_S, EntranceDirector

    pygame.init()
    PR.install()
    sim, _sfx = play3d.make_match(
        "hbk", "vader", seed=105, headless=True, mode="tag",
        p1_partner="jannetty", p2_partner="bambam",
    )
    ed = EntranceDirector(sim)
    assert len(ed.slots) == 2, f"Expected 2 team entrance slots, got {len(ed.slots)}"
    assert ed.slots[0].partner is not None and ed.slots[1].partner is not None
    assert {ed.slots[0].legend_id, ed.slots[0].partner.legend_id} == {"vader", "bambam"}
    assert {ed.slots[1].legend_id, ed.slots[1].partner.legend_id} == {"hbk", "jannetty"}

    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    dt = 1.0 / 60.0

    # Walk partway down ramp for Team 1 (2 wrestler rigs visible + live 3D referee waiting in ring)
    for _ in range(int(3.0 / dt)):
        ed.update(dt)
    items_t1 = ed.build_live_items()
    wrestlers_t1 = [it for it in items_t1 if it.get("legend") != "referee"]
    assert len(wrestlers_t1) == 2, f"Expected 2 wrestler rigs during 1st team ramp walk, got {len(wrestlers_t1)}"
    hud3d.draw_entrance(surf, ed, 3.0)

    # Advance to Team 2's ramp walk -> all 4 wrestler rigs visible simultaneously (Team 1 in ring/apron + Team 2 on ramp)
    for _ in range(int((ENTRANCE_DURATION_S + 0.5) / dt)):
        ed.update(dt)
    assert ed.active_idx == 1
    items_t2 = ed.build_live_items()
    wrestlers_t2 = [it for it in items_t2 if it.get("legend") != "referee"]
    assert len(wrestlers_t2) == 4, f"Expected all 4 wrestler rigs visible during 2nd team entrance, got {len(wrestlers_t2)}"
    hud3d.draw_entrance(surf, ed, ENTRANCE_DURATION_S + 3.5)

    # Finish entrance + handoff cleanly
    for _ in range(int((ENTRANCE_DURATION_S + HANDOFF_DURATION_S + 0.5) / dt)):
        ed.update(dt)
        if ed.done:
            break
    assert ed.done is True and ed.bell_rung is True
    print("[PASS] 5. 2v2 Tag Team duo ring entrances (all 4 live rigs, combined-weight chyron & bell handoff)")


def test_tag_menu_partner_picker_and_hud_smoke() -> None:
    import exhibition3d as EX
    import play3d
    import prototype as PR
    from render3d import hud3d, studio_ui as UI

    pygame.init()
    PR.install()
    legends = EX._setup()
    assert ("TAG TEAM", "2v2 with hot tags & partner saves", "tag", "tag") in EX.MATCH_TYPES
    assert (ROOT / "assets" / "ui3d" / "tile_tag_team.png").exists(), "Missing assets/ui3d/tile_tag_team.png"
    UI.tile_art(pygame.Surface((320, 180), pygame.SRCALPHA), "tag", pygame.Rect(0, 0, 320, 180))

    surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
    menu = EX.Menu(legends, {}, {})

    # Render Match Type 6-card menu with Tag Team selected
    menu.draw_type(surf, 1.2, 1, "hbk", "vader")

    # Render Partner Picker for both P1 Partner and CPU Partner phases
    menu.draw_tag_partners(surf, 1.5, 13, 12, 2, 13, 0)
    menu.draw_tag_partners(surf, 2.0, 3, 12, 2, 13, 1)

    # Render live Tag Team HUD including apron bars & pulsing HOT TAG prompt
    sim, _sfx = play3d.make_match(
        "hbk", "vader", seed=106, headless=True, mode="tag",
        p1_partner="jannetty", p2_partner="bambam",
    )
    sim.wrestlers[0].damage = 82.0
    sim.wrestlers[0].x = sim.wrestlers[1].x + 30.0
    sim.wrestlers[0].y = sim.wrestlers[1].y + 20.0
    surf.fill((0, 0, 0, 0))
    hud3d.draw(surf, sim, 3.0)
    print("[PASS] 6. Tag Team 6-card menu tile, 4-wrestler Partner Picker & live Tag HUD smoke test")


def main() -> None:
    test_bambam_live_3d_legend()
    test_tag_team_4_wrestler_setup()
    test_hot_tag_swap_and_no_accidental_bail()
    test_apron_reach_pose_and_partner_save()
    test_tag_duo_entrances()
    test_tag_menu_partner_picker_and_hud_smoke()
    print("\nALL 6 3D EXHIBITION TAG TEAM & BAM BAM BIGELOW GATES PASSED!")


if __name__ == "__main__":
    main()
