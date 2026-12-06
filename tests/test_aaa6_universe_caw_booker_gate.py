"""AAA-6 Gate: Living Universe 2.0, 3D In-Ring Angles, 3D Creation Suite (CAW/Belt/Arena) & Claude Booker 2.0."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame


def test_aaa6_universe_caw_booker() -> None:
    pygame.init()
    import claude_booker as CB
    import federation3d as FED
    import roster as R
    from caw3d import CAWProfile, CreationSuiteStore, CustomArena, CustomBelt
    from render3d.angle_director import AngleBeat, AngleDirector3D

    # 1. Real 3D In-Ring Angle & Promo Director (with custom script & broadcast overlay)
    ad = AngleDirector3D(
        "mitb_cashin", "hbk", "hogan",
        actor_a_name="SHAWN MICHAELS", actor_b_name="HULK HOGAN",
        show_name="WRESTLEMANIA",
    )
    ov = pygame.Surface((1280, 720), pygame.SRCALPHA)
    ad.draw_overlay(ov)
    for _ in range(180):
        ad.update(1.0 / 30.0)
    assert ad.done is True

    # 2. Unified 3D Creation Suite: CAW, Custom Belt & Custom Arena + persistence + live roster registration
    with tempfile.TemporaryDirectory() as td:
        store = CreationSuiteStore(root_dir=Path(td))
        caw = CAWProfile(
            caw_id="caw_dan_titan",
            name="DAN THE TITAN",
            nickname="THE ARCHITECT",
            base_legend="hogan",
            archetype="powerhouse",
            finisher="TITAN POWERBOMB",
            strength=94, grappling=90, striking=88, speed=84, toughness=92, aerial=78, charisma=95,
        )
        store.add_wrestler(caw)
        assert caw.ovr >= 88
        assert "caw_dan_titan" in R.ROSTER_BY_ID
        belt = CustomBelt("custom_hardcore", "HARDCORE 24/7 CHAMPIONSHIP", division="singles", plate_style="silver")
        arena_cfg = CustomArena("custom_msg", "EMPIRE GARDEN", lighting_mood="ppv_gold")
        store.add_belt(belt)
        store.add_arena(arena_cfg)

        store2 = CreationSuiteStore(root_dir=Path(td))
        assert len(store2.wrestlers) == 1 and store2.wrestlers[0].name == "DAN THE TITAN"
        assert len(store2.belts) == 1 and store2.belts[0].belt_id == "custom_hardcore"
        assert len(store2.arenas) == 1 and store2.arenas[0].lighting_mood == "ppv_gold"
        # Clean up test CAW from global roster after check
        R.ROSTER[:] = [r for r in R.ROSTER if r["id"] != "caw_dan_titan"]
        R.ROSTER_BY_ID.pop("caw_dan_titan", None)

    # 3. Living Universe 2.0: Auto-Rivalry Card Injection + PPV Blowoff Resolution + GM Ratings War + MITB Cash-In
    fst = FED.new_federation()
    riv = fst.create_rivalry(["bret"], ["hbk"], kind="singles", heat=82, target_ppv_month=fst.month)
    assert riv is not None
    fst.show_kind = "ppv"
    fst.auto_book_card(force=True)
    assert any(m.rivalry_id == riv.rivalry_id for m in fst.card), "auto_book_card must auto-inject active rivalry"
    riv_slot = next(i for i, m in enumerate(fst.card) if m.rivalry_id == riv.rivalry_id)
    out = fst.record_match_result(riv_slot, "bret", stars=4.75)
    assert riv.active is False, "Rivalry blowoff at target_ppv_month must auto-resolve!"
    assert "BLOWOFF" in out.get("rivalry_note", "")

    fst.enable_gm_mode(True)
    assert fst.gm_mode is True and len(fst.brand_map) > 10
    gm_res = fst.evaluate_weekly_ratings()
    assert gm_res["tv_rating"] >= 1.0 and gm_res["rival_rating"] >= 1.0

    fst.mitb_holder = "macho"
    cash_m = fst.trigger_mitb_cashin()
    assert cash_m is not None and cash_m.title_id == "world" and fst.mitb_holder is None

    # 4. Claude Booker 2.0: Promo Dialogue Scripts, Custom Commentary, MITB & Undo Last Plan
    fake_plan = {
        "booker_note": "Booking a fiery promo & MITB holder!",
        "mitb_holder": "vader",
        "promo_scripts": [{"speaker": "vader", "target": "hogan", "line": "IT'S VADER TIME!!", "kind": "callout"}],
        "custom_commentary": ["GORILLA: VADER HAS THAT BRIEFCASE AND NOBODY IS SAFE!"],
    }
    sess = CB.ClaudeBookerSession(runner=lambda _p: fake_plan)
    sess.pending_plan = fake_plan
    sess.status = "done"
    applied = sess.poll_apply(fst)
    assert applied is not None and fst.mitb_holder == "vader" and len(fst.pending_promos) == 1
    assert sess.can_undo() is True
    assert sess.undo_last_plan(fst) is True
    assert fst.mitb_holder is None and len(fst.pending_promos) == 0

    print("AAA-6 LIVING UNIVERSE 2.0, 3D ANGLES, CAW SUITE & CLAUDE BOOKER 2.0 GATE PASSED!")


if __name__ == "__main__":
    test_aaa6_universe_caw_booker()
