"""Sprint 2 Automated Verification Gate — Wrestling Personality, Alignment, Heel Mechanics,
Weight-Class Move Gating, 3-Zone Limb Wear, Ring-General AI & Heel Commentary.
"""

from __future__ import annotations

import os
from pathlib import Path
import random
import sys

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
screen = pygame.display.set_mode((1280, 720))

import main as gm
from ai_brain import choose_ai_grapple_button, decide_ai
from combat_rules import (
    can_use_dropkick,
    can_use_springboard,
    compute_escape_window,
    finisher_limb_zone,
    limb_head_dizzy_mult,
    limb_speed_mult,
    limb_submission_pressure,
    limb_zone_for_move,
    turnbuckle_perch_z,
)
from commentary import CommentaryEngine
from hud_renderer import draw_match_hud
from moves import MOVE_DEFS
from roster import ROSTER, ROSTER_BY_ID
from select_screen import WrestlerSelectScreen
from sfx import MOVE_NAME_TO_CALL_CUE, SoundBank
from sim_core import FIXED_DT
from sprite_32bit import load_32bit_portraits


class SpySFX:
    """Minimal audio spy recording cues played (compatible with DummySFX interface)."""

    def __init__(self) -> None:
        self.cues: list[str] = []
        self.pops: list[float] = []
        self.callouts: list[str] = []

    def play(self, cue: str, *args, **kwargs) -> None:
        self.cues.append(cue)

    def play_crowd_pop(self, strength: float = 0.5) -> None:
        self.pops.append(float(strength))

    def play_bell_start(self) -> None:
        self.cues.append("bell_start")

    def play_bell_finish(self) -> None:
        self.cues.append("bell_finish")

    def play_move_callout(self, move_name: str, *args, **kwargs) -> None:
        self.callouts.append(move_name)

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def test_1_roster_alignment_taunts_and_archetype_kits() -> None:
    valid_moves = set(MOVE_DEFS.keys()) | {"IRISH WHIP"}
    assert len(ROSTER) == 48
    crit_sets = set()
    align_counts = {"face": 0, "heel": 0, "tweener": 0}
    for ent in ROSTER:
        al = ent.get("alignment")
        assert al in align_counts, f"{ent['id']} invalid alignment {al!r}"
        align_counts[al] += 1
        assert ent.get("alignment_label") in ("BABYFACE", "HEEL", "TWEENER")
        assert ent.get("taunt_callout") and ent.get("taunt_perk")
        sig = ent["signature_grapple_loadout"]
        for tmap in sig.values():
            for b in ("A", "B", "X", "Y"):
                assert tmap[b] in valid_moves, f"{ent['id']} invalid sig move {tmap[b]}"
        crit_sets.add((sig["CRITICAL"]["A"], sig["CRITICAL"]["B"], sig["CRITICAL"]["X"]))

    assert align_counts["face"] >= 8 and align_counts["heel"] >= 8 and align_counts["tweener"] >= 4
    assert len(crit_sets) >= 8, f"Expected archetype-varied Critical grapple loadouts, got only {len(crit_sets)}"
    assert "RAZOR'S EDGE" not in ROSTER_BY_ID["bret"]["signature_grapple_loadout"]["CRITICAL"].values()
    assert ROSTER_BY_ID["hall"]["signature_grapple_loadout"]["CRITICAL"]["A"] == "RAZOR'S EDGE"
    assert MOVE_NAME_TO_CALL_CUE.get("FIGURE-FOUR") == "call_figure_four"
    assert MOVE_NAME_TO_CALL_CUE.get("GORILLA PRESS") == "call_gorilla_press"
    print(f"[SPRINT2 1/6] Roster Alignment ({align_counts}), Taunts, Archetype Critical Kits ({len(crit_sets)} variants) & SFX Keys: PASS!")


def test_2_alignment_taunts_and_heel_commentary() -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=101, load_assets=False, fixed_seed=101)
    sim.start_match({"roster_ids": ["hbk", "flair"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=101)
    hbk, flair = sim.wrestlers[0], sim.wrestlers[1]

    # Match start commentary queues Brain opening banter!
    assert sim.commentary.current is not None and sim.commentary.followup is not None
    assert sim.commentary.followup.speaker == "BRAIN"

    # HBK (Face) Tuning Up the Band -> +18 momentum & crowd pop!
    sfx.cues.clear(); sfx.pops.clear()
    sim.handle_action(hbk, "TAUNT", 0.0, 0.0, sfx)
    assert hbk.momentum >= 18.0
    assert len(sfx.pops) >= 1 and "crowd_boo" not in sfx.cues
    assert any("TUNING UP THE BAND" in c.text for c in sim.callouts)

    # Flair (Heel) WOOOOO -> draws nuclear crowd_boo!
    sfx.cues.clear(); sfx.pops.clear()
    sim.handle_action(flair, "TAUNT", 0.0, 0.0, sfx)
    assert "crowd_boo" in sfx.cues
    assert any("WOOOOO" in c.text for c in sim.callouts)

    # Commentary favors Heels & roasts Faces via Brain follow-up + legend finisher call!
    ce = CommentaryEngine()
    ce.trigger("finisher", a="RIC FLAIR", b="BRET HART", move="FIGURE-FOUR", a_align="heel", a_id="flair", priority=90)
    assert ce.current is not None and "FIGURE-FOUR" in ce.current.text
    assert ce.followup is not None and ce.followup.speaker == "BRAIN"
    heel_line = ce.followup.text
    ce.reset()
    ce.trigger("finisher", a="HULK HOGAN", b="RIC FLAIR", move="ATOMIC LEG DROP", a_align="face", a_id="hogan", priority=90)
    assert ce.current is not None and "HULKAMANIA" in ce.current.text
    assert ce.followup is not None and ce.followup.text != heel_line
    print("[SPRINT2 2/6] Alignment Taunts, Crowd Heat/Boos, Legend Calls & Heel-Biased Brain Commentary: PASS!")


def test_3_dirty_pins_and_grapple_foul_dq() -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=202, load_assets=False, fixed_seed=202)
    sim.start_match({"roster_ids": ["flair", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=202)
    flair, bret = sim.wrestlers[0], sim.wrestlers[1]

    # Dirty Pin gives tighter escape window than clean pin
    w_clean, s_clean = compute_escape_window(80.0, False, dirty_pin=False)
    w_dirty, s_dirty = compute_escape_window(80.0, False, dirty_pin=True)
    assert w_dirty < w_clean and s_dirty > s_clean

    # Down + X on >=74% downed foe triggers Heel Dirty Pin!
    bret.damage = 82.0
    bret.start_state("down")
    bret.down_duration = 5.0
    bret.x, bret.y = 640.0, 385.0
    flair.x, flair.y = 620.0, 385.0
    sim.handle_action(flair, "X", 0.0, 1.0, sfx)
    pin_it = sim.match.active_pin_or_sub()
    assert pin_it is not None and pin_it.kind == "pin" and pin_it.dirty_pin is True
    assert pin_it.dirty_pin_label in ("FEET ON THE ROPES", "PULLING THE TIGHTS")

    # Grapple fouls in front of watching Ref accumulate real DQ warnings -> DQ on 2nd offense!
    sim.start_match({"roster_ids": ["flair", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=203)
    flair, bret = sim.wrestlers[0], sim.wrestlers[1]
    flair.x, flair.y, flair.facing = 610.0, 385.0, "R"
    bret.x, bret.y, bret.facing = 664.0, 385.0, "L"
    sim.ref.x, sim.ref.y, sim.ref.facing = 520.0, 360.0, "R"
    assert sim.ref.is_watching(flair.x, flair.y)
    for expected_w in (1, 2):
        assert sim.match.try_grapple(flair, bret, sfx)
        it = sim.match.interactions[0]
        it._enter_choose(flair, bret)
        it.start_throw("EYE RAKE", sfx, sim.match, callouts=sim.callouts, allow_reverse=False)
        for tk in range(1, 55):
            sim.hit_stop = 0.0
            sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            if it.done:
                break
        assert sim.ref.dq_warnings.get(id(flair), 0) == expected_w
        if expected_w == 2:
            assert sim.match.is_victory and sim.match.winner is bret and sim.telemetry.finish_reason == "dq"
        else:
            flair.start_state("idle"); bret.start_state("idle")
            flair.x, bret.x = 610.0, 664.0
    print("[SPRINT2 3/6] Heel Dirty Pins (Tighter Window) & Ref-Watched Grapple Foul 2-Strike DQ: PASS!")


def test_4_weight_class_move_gating() -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=303, load_assets=False, fixed_seed=303)
    sim.start_match({"roster_ids": ["yokozuna", "hbk"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=303)
    yoko, hbk = sim.wrestlers[0], sim.wrestlers[1]

    assert not can_use_dropkick(yoko.weight_class) and can_use_dropkick(hbk.weight_class)
    assert not can_use_springboard(yoko.weight_class) and can_use_springboard(hbk.weight_class)
    assert turnbuckle_perch_z(yoko.weight_class) < turnbuckle_perch_z(hbk.weight_class)

    # Running B as Yokozuna stays grounded (no flying dropkick vz!)
    yoko.start_state("rope_rebound")
    yoko.trigger_kick(sfx)
    assert yoko.vz == 0.0, f"Yokozuna should NOT launch into a flying dropkick (vz={yoko.vz})"

    # Apron A as Yokozuna throws Apron Club instead of Springboard Dive!
    yoko.ring_zone = "apron_l"
    yoko.start_state("idle")
    sim.handle_action(yoko, "A", 0.0, 0.0, sfx)
    assert yoko.state == "punch" and any("APRON CLUB" in c.text for c in sim.callouts)

    # Corner Y as Yokozuna perches on 2nd rope (z=58) instead of 96!
    yoko.ring_zone = "ring"; yoko.outside_ring = False
    yoko.start_state("idle")
    yoko.x, yoko.y = 310.0, 295.0
    yoko.trigger_rope_or_corner(0.0, sim.ring, sfx)
    assert yoko.state == "top_rope" and yoko.z == 58.0

    # AI Yokozuna NEVER climbs turnbuckle (0/200), while HBK climbs frequently!
    yoko.start_state("idle"); hbk.start_state("down"); hbk.damage = 60.0; hbk.x, hbk.y = 640.0, 385.0
    rng_y = random.Random(77)
    yoko_climbs = sum(
        1 for _ in range(200)
        if (setattr(yoko, "ai_attack_cooldown", 0.0) or True)
        and decide_ai(yoko, [yoko, hbk], sim.match, sim.ring, FIXED_DT, rng=rng_y, ref=sim.ref).btn == "Y"
    )
    assert yoko_climbs == 0, f"Super-heavy Yokozuna AI climbed turnbuckle {yoko_climbs} times!"
    print("[SPRINT2 4/6] Weight-Class Move Gating (No Flying Yokozuna Dropkicks/Springboards/AI Climbs): PASS!")


def test_5_ring_general_ai_psychology() -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=404, load_assets=False, fixed_seed=404)
    sim.start_match({"roster_ids": ["flair", "bret"], "p2_is_human": False, "match_mode": "SINGLES"}, sfx, seed=404)
    flair, bret = sim.wrestlers[0], sim.wrestlers[1]
    flair.x, flair.y = 610.0, 385.0
    bret.x, bret.y = 664.0, 385.0

    # Dirty Heel AI exploits bumped ref with EYE RAKE (X in SIGNATURE LOW), avoids it when ref watches on 1 warning!
    sim.ref.trigger_bump()
    rng_blind = random.Random(55)
    blind_fouls = sum(
        1 for _ in range(200)
        if choose_ai_grapple_button(flair, bret, grapple_loadout_mode="SIGNATURE", ref=sim.ref, rng=rng_blind)[0] == "X"
    )
    sim.ref.reset_match()
    sim.ref.x, sim.ref.y, sim.ref.facing = 500.0, 385.0, "R"
    sim.ref.dq_warnings[id(flair)] = 1
    rng_watch = random.Random(55)
    watched_fouls = sum(
        1 for _ in range(200)
        if choose_ai_grapple_button(flair, bret, grapple_loadout_mode="SIGNATURE", ref=sim.ref, rng=rng_watch)[0] == "X"
    )
    assert blind_fouls > watched_fouls + 40, f"Flair AI wasn't ref-aware! blind={blind_fouls}, watched={watched_fouls}"

    # NO DQ AI at ringside steers to and picks up steel chair!
    sim.start_match({"roster_ids": ["austin", "rock"], "p2_is_human": False, "match_mode": "NO DQ"}, sfx, seed=405)
    austin, rock = sim.wrestlers[0], sim.wrestlers[1]
    austin.outside_ring = True; rock.outside_ring = True
    austin.x, austin.y = sim.ring.chair_pos[0] + 20.0, sim.ring.chair_pos[1]
    rock.x, rock.y = 900.0, 670.0
    austin.ai_attack_cooldown = 0.0
    dec_wpn = decide_ai(austin, [austin, rock], sim.match, sim.ring, FIXED_DT, rng=random.Random(9), ref=sim.ref)
    assert dec_wpn.btn == "X", f"Expected NO DQ AI next to chair to press X to pick it up, got {dec_wpn}"
    print(f"[SPRINT2 5/6] Ring-General AI (Ref-Aware Heel Fouls {blind_fouls} vs {watched_fouls}, No DQ Weapon Pickup): PASS!")


def test_6_limb_wear_submission_credit_and_ui() -> None:
    sfx = SpySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=505, load_assets=False, fixed_seed=505)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=505)
    bret, hogan = sim.wrestlers[0], sim.wrestlers[1]

    # Limb wear pure rules + walk limp + dizzy boost + submission pressure!
    assert limb_zone_for_move("kick", "technical") == "legs"
    assert finisher_limb_zone("SHARPSHOOTER") == "legs"
    assert limb_speed_mult(85.0) < 0.94
    assert limb_head_dizzy_mult(85.0) > 1.15
    d_fresh, _ = limb_submission_pressure(0.0)
    d_red, _ = limb_submission_pressure(90.0)
    assert d_red > d_fresh * 1.2

    # Submission finisher credits MatchRating telemetry, commentary & keeps Sharpshooter from grapple!
    hogan.apply_limb_wear("legs", 80.0)
    hogan.damage = 55.0
    bret.momentum = 100.0
    bret.x, bret.y = 610.0, 385.0
    hogan.x, hogan.y = 665.0, 385.0
    assert sim.match.try_finisher(bret, hogan, sfx)
    sub_it = sim.match.active_pin_or_sub()
    assert sub_it is not None and sub_it.kind == "submission" and sub_it.move_name == "SHARPSHOOTER"
    assert sim.telemetry.finishers_hit == 1
    assert "SHARPSHOOTER" in sim.telemetry.distinct_moves
    assert sim.commentary.current is not None and "SHARPSHOOTER" in sim.commentary.current.text

    # Grapple-triggered submission finisher stays Sharpshooter (no generic Piledriver downgrade!)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=506)
    bret2, hogan2 = sim.wrestlers[0], sim.wrestlers[1]
    bret2.momentum = 100.0
    bret2.x, bret2.y, bret2.facing = 610.0, 385.0, "R"
    hogan2.x, hogan2.y, hogan2.facing = 664.0, 385.0, "L"
    assert sim.match.try_grapple(bret2, hogan2, sfx)
    it_g = sim.match.interactions[0]
    it_g.phase = "mash"; it_g.mash_elapsed = 0.50; it_g.meter = 0.70
    it_g._apply_contest_batch([(bret2, "FIN", 0.0, 0.0)], sfx, sim.match, callouts=sim.callouts)
    assert it_g.kind == "submission" and it_g.move_name == "SHARPSHOOTER"

    # Render HUD with visible H/T/L limb pips & Select Screen Identity Strip without errors!
    portraits = load_32bit_portraits(str(ASSETS))
    font = pygame.font.SysFont("segoeui", 14, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    draw_match_hud(screen, sim.wrestlers, portraits, 45.0, "SINGLES", 0, 0, font, small_font)
    sel = WrestlerSelectScreen(portraits)
    sel.draw(screen, 0)
    print("[SPRINT2 6/6] 3-Zone Limb Wear (Limp/Dizzy/Sub Pressure), Submission Finisher Credit & UI Render: PASS!")


def main() -> None:
    test_1_roster_alignment_taunts_and_archetype_kits()
    test_2_alignment_taunts_and_heel_commentary()
    test_3_dirty_pins_and_grapple_foul_dq()
    test_4_weight_class_move_gating()
    test_5_ring_general_ai_psychology()
    test_6_limb_wear_submission_credit_and_ui()
    print("\n=== ALL 6/6 SPRINT 2 PERSONALITY, ALIGNMENT, LIMB WEAR & RING-GENERAL AI CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
