"""AAA-1 Gate: Bug Fixes, Combat Unification & Bypassed Broadcast Systems."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame


def test_aaa1_unification_and_broadcast() -> None:
    pygame.init()
    import prototype as PR
    import sim_grapple as SG
    import play3d
    import audio3d
    import federation3d as FED
    import claude_booker as CB
    import exhibition3d as EX
    from combat_tactics import ensure_tactics, draw_tactical_hud
    from render3d import hud3d

    # 1. Sound whitelist unblocks broadcast, announcer, weapon, ladder, ref & UI SFX
    PR.LIVE_CROWD_AUDIO = True
    for key in (
        "announcer_bell", "announcer_finisher", "announcer_near_fall", "announcer_winner",
        "announcer_one_fall", "intro_hogan", "call_finisher", "chair_hit", "table_break",
        "ladder_hit", "cage_slam", "ref_count", "bell", "crowd_ooh", "crowd_pop_big",
        "menu_move", "menu_confirm",
    ):
        assert PR.sound_allowed(key), f"sound_allowed blocked {key}"

    # 2. Victory music routing
    assert audio3d.music_scene_for("match", is_victory=False) == "match"   # WRC34: quiet music under the match
    assert audio3d.music_scene_for("match", is_victory=True) == "victory"
    assert audio3d.MUSIC_FOR_SCENE.get("victory") == "wf_bgm_victory.wav"

    # 3. Federation & Claude Booker include ladder + nodq + cycle_ppv_ring
    assert "ladder" in FED.BOOKABLE_MODES and "nodq" in FED.BOOKABLE_MODES
    assert "ladder" in FED.SINGLES_TITLE_MODES and "nodq" in FED.SINGLES_TITLE_MODES
    fst = FED.new_federation()
    r0 = fst.ppv_ring_for(1)
    r1 = fst.cycle_ppv_ring(1, 1)
    assert r1 != r0 and fst.ppv_ring_for(1) == r1
    bp = CB.build_booker_prompt(fst, "book a ladder match")
    assert "ladder" in bp and "nodq" in bp and "hiac" in bp
    for alias, expected in (("flair", "flair"), ("sting", "sting"), ("diesel", "diesel"), ("bulldog", "bulldog"), ("jake", "jake")):
        resolved = CB._resolve_legend_id(alias, [expected])
        assert resolved == expected, f"Claude Booker alias failed: {alias} -> {resolved}"

    # 4. Custom rules & Ladder / No DQ match creation
    sim_nodq, _ = play3d.make_match("hogan", "macho", 11, headless=True, mode="nodq")
    assert not sim_nodq.rules.dq_enabled and not sim_nodq.rules.countout_enabled

    sim_cr, _ = play3d.make_match(
        "bret", "hbk", 12, headless=True, mode="singles",
        custom_rules={"falls_to_win": 2, "win_ko": True, "starting_momentum": 50.0},
    )
    assert sim_cr.rules.falls_to_win == 2 and sim_cr.rules.win_ko is True
    assert sim_cr.wrestlers[0].momentum >= 50.0

    sim_ldr, sfx_ldr = play3d.make_match("hbk", "razor", 13, headless=True, mode="ladder")
    assert sim_ldr.match_mode == "LADDER"
    if getattr(sim_ldr, "belt", None) is not None:
        sim_ldr.belt.unhook_prog = 0.55
    ov = pygame.Surface((1280, 720), pygame.SRCALPHA)
    hud3d.draw(ov, sim_ldr, 1.0)
    assert pygame.image.tobytes(ov, "RGBA").count(b"\x00") < 1280 * 720 * 4

    # 5. Commentary 3D ticker, Crowd Chant 3D banner, and Live Match Banner render cleanly
    sim_cr.commentary.trigger("finisher", a="BRET HART", b="SHAWN MICHAELS", move="SHARPSHOOTER", priority=95)
    sim_cr.atmosphere.update(2.0)
    sim_cr.atmosphere.add_heat(80.0, force_chant="THIS IS AWESOME!!")
    sim_cr.match.flash_banner("SHARPSHOOTER LOCKED IN!!", 2.0)
    ov2 = pygame.Surface((1280, 720), pygame.SRCALPHA)
    assert sim_cr.commentary.draw_3d(ov2) is True
    assert sim_cr.atmosphere.draw_chant_3d(ov2) is True
    hud3d._draw_live_banner(ov2, sim_cr, 1.0)

    # 6. Combat Tactics: Limb sync + Giant Juggernaut Armor comeback + Rumble H/B/L hide + no dual pin bar
    sim_g, sfx_g = play3d.make_match("andre", "hbk", 14, headless=True, mode="singles")
    tac = ensure_tactics(sim_g)
    w_a, w_b = sim_g.wrestlers[0], sim_g.wrestlers[1]
    w_a.limb_head = 42.0
    tac.step(sim_g, 1.0 / 60.0, (0.0, 0.0), False, sfx_g)
    assert tac.get_limbs(w_a)["head"] >= 42.0
    w_a.damage = 78.0
    tac.prev_dmg[id(w_a)] = 78.0
    tac.comeback_timer[id(w_a)] = 4.0
    tac.comeback_kind[id(w_a)] = "giant"
    w_a.state = "hit"
    w_a.damage = 88.0
    tac.step(sim_g, 1.0 / 60.0, (0.0, 0.0), False, sfx_g)
    assert w_a.state == "idle" and w_a.damage < 85.0, "Giant Juggernaut Armor should no-sell hit & reduce damage"

    sim_rr, sfx_rr = play3d.make_match("hogan", "macho", 15, headless=True, mode="rumble")
    tac_rr = ensure_tactics(sim_rr)
    tac_rr.step(sim_rr, 1.0 / 60.0, (0.0, 0.0), False, sfx_rr)
    ov_rr = pygame.Surface((1280, 720), pygame.SRCALPHA)
    draw_tactical_hud(ov_rr, sim_rr, 1.0)  # must not crash or draw H/B/L bars in Rumble

    # 7. Stun finisher closes infinite free-finisher exploit (routes via sim_grapple._finisher & consumes momentum)
    PR.install()
    sim_f, sfx_f = play3d.make_match("hogan", "macho", 16, headless=True, mode="singles")
    p1, p2 = sim_f.wrestlers[0], sim_f.wrestlers[1]
    p1.x, p1.y = 0.0, 0.0
    p2.x, p2.y = 50.0, 0.0
    p2.state = "dizzy"
    p1.momentum = 20.0
    kind_low, _ = PR.filter_action(sim_f, p1, "X")
    assert kind_low != "stun_finisher", "stun_finisher must require momentum >= 100"
    p1.momentum = 100.0
    kind_hi, _ = PR.filter_action(sim_f, p1, "X")
    assert kind_hi == "stun_finisher", f"Expected stun_finisher at 100 momentum, got {kind_hi}"
    sim_f.handle_action(p1, "X", 0.0, 0.0, sfx_f)
    assert p1.momentum < 100.0, f"stun_finisher must consume momentum via sim_grapple._finisher (still {p1.momentum})"

    # 8. Exhibition Menu: 10 match types (including ladder & nodq), Custom Rules hitzones, full roster in Fed Tab 2
    modes_in_menu = [m[3] for m in EX.MATCH_TYPES]
    assert len(EX.MATCH_TYPES) == 14 and "tables" not in modes_in_menu and "triple" in modes_in_menu and "ladder" in modes_in_menu and "nodq" in modes_in_menu
    import roster as R
    legends = [e for e in R.ROSTER]
    menu = EX.Menu(legends, {}, {})
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    from match_rules import MatchRules
    menu.draw_type(surf, 0.5, 0, legends[0]["id"], legends[1]["id"], custom_rules=MatchRules())
    rule_hits = [h for h in menu.hits.zones() if h.action == "ex_rule_toggle"]
    assert len(rule_hits) >= 6, f"Expected custom rule toggle hitzones, got {len(rule_hits)}"

    menu.draw_fed_hub(surf, 0.5, fst, 0, tab=2, roster_subtab=0, sel_lid=legends[0]["id"])
    roster_picks = [h for h in menu.hits.zones() if h.action == "fed_roster_pick"]
    assert len(roster_picks) == len(legends), f"Expected all {len(legends)} legends in Fed Roster tab, got {len(roster_picks)}"

    print("AAA-1 UNIFICATION & BROADCAST GATE PASSED!")


if __name__ == "__main__":
    test_aaa1_unification_and_broadcast()
