"""Automated verification gate for the 3D WWF World Heavyweight Championship Title Ladder mode."""
from __future__ import annotations

import os
import random
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import roster
import title_ladder3d as TL


def test_clone_free_rungs_for_every_3d_legend():
    ids = roster.three_d_ids()
    assert len(ids) >= 8, f"Expected >= 8 live 3D legends, got {len(ids)}: {ids}"

    for pid in ids:
        rungs = TL.build_rungs(pid, ids)
        assert len(rungs) == len(ids) - 1, f"{pid}: expected everyone else, got {len(rungs)}"   # WRC22
        opps = [r["opp_id"] for r in rungs]
        assert pid not in opps, f"Clone detected for {pid} in {opps}"
        assert len(set(opps)) == len(opps), f"Duplicate opponent in ladder for {pid}: {opps}"
        # WrestleMania main event on final rung
        assert rungs[-1]["is_title"] is True
        assert rungs[-1]["event"] == "WRESTLEMANIA"
        assert rungs[-1]["diff"] == "HARD"
        # Champion prestige check: Hogan defends unless player picked Hogan (then Macho Man steps up)
        expected_champ = "macho" if pid == "hogan" else "hogan"
        assert rungs[-1]["opp_id"] == expected_champ, f"{pid}: expected champ {expected_champ}, got {rungs[-1]['opp_id']}"
        # Steel Cage main events along the way, the last one right before the title match
        cage_rungs = [r for r in rungs if r["mode"] == "cage"]
        assert cage_rungs[-1] is rungs[-2] and all(r["event"] == TL.CAGE_EVENT for r in cage_rungs)
    print(f"[PASS] 1. Clone-free, beat-everyone WWF Title Ladder verified for all {len(ids)} live 3D legends")


def test_full_climb_loss_retry_defenses_and_persistence():
    ids = roster.three_d_ids()
    rng = random.Random(42)
    with tempfile.TemporaryDirectory() as tmp:
        save_path = Path(tmp) / "ladder_test_save.json"
        store = TL.TitleLadderStore(path=save_path)
        run = store.start_new_run("hbk", ids)
        assert run.current_idx == 0 and not run.is_champion

        # Simulate a loss on Rung 1 -> stays on Rung 1 for rematch
        res_loss = store.record_match_outcome(False, ids, stars=3.25, method="PINFALL", duration_s=120.0, rng=rng)
        assert res_loss["outcome"] == "LOSS_RETRY"
        assert store.active_run.current_idx == 0
        assert store.active_run.losses == 1 and store.active_run.rungs[0]["attempts"] == 1

        # Win every match up to the champion
        last = len(ids) - 2
        for expected_idx in range(last):
            res = store.record_match_outcome(True, ids, stars=4.0, method="PINFALL", duration_s=180.0, rng=rng)
            assert res["outcome"] == "ADVANCE"
            assert store.active_run.current_idx == expected_idx + 1
            assert store.active_run.rungs[expected_idx]["completed"] is True

        # Reload from JSON mid-run right before WrestleMania!
        reloaded = TL.TitleLadderStore(path=save_path)
        assert reloaded.active_run is not None
        assert reloaded.active_run.player_id == "hbk"
        assert reloaded.active_run.current_idx == last
        assert reloaded.active_run.current_bout()["event"] == "WRESTLEMANIA"
        assert reloaded.active_run.current_bout()["opp_id"] == "hogan"

        # Win WrestleMania WWF World Heavyweight Championship!
        res_champ = reloaded.record_match_outcome(True, ids, stars=5.0, method="SWEET CHIN MUSIC", duration_s=310.0, rng=rng)
        assert res_champ["outcome"] == "NEW_CHAMPION"
        assert reloaded.active_run.is_champion is True
        assert reloaded.reigning_champion == "hbk"
        assert reloaded.champion_titles_for("hbk") == 1
        assert reloaded.active_run.next_defense is not None
        assert reloaded.active_run.next_defense["opp_id"] != "hbk"

        # Complete 3 successful Title Defenses (3rd defense must be a Steel Cage!)
        for def_i in range(1, 4):
            bout = reloaded.active_run.current_bout()
            assert bout["is_defense"] is True and bout["defense_num"] == def_i
            if def_i == 3:
                assert bout["mode"] == "cage", "3rd title defense must be Steel Cage"
            res_def = reloaded.record_match_outcome(True, ids, stars=4.5, method="PINFALL", duration_s=215.0, rng=rng)
            assert res_def["outcome"] == "TITLE_RETAINED"
            assert reloaded.active_run.defenses == def_i

        assert reloaded.best_defenses_for("hbk") == 3

        # Lose 4th Title Defense -> reign ends cleanly and belt changes hands
        opp_new_champ = reloaded.active_run.current_bout()["opp_id"]
        res_end = reloaded.record_match_outcome(False, ids, stars=4.25, method="PINFALL", duration_s=240.0, rng=rng)
        assert res_end["outcome"] == "TITLE_LOST"
        assert reloaded.active_run.reign_ended is True
        assert reloaded.active_run.is_champion is False
        assert reloaded.reigning_champion == opp_new_champ
    print("[PASS] 2. Full beat-everyone climb, loss retry, JSON persistence, WrestleMania coronation, 3 defenses & title loss")


def test_live_match_difficulty_and_hud_smoke():
    import pygame
    import play3d
    import prototype
    from render3d import hud3d

    pygame.init()
    prototype.install()
    ids = roster.three_d_ids()
    prototype.allow_legends(ids)

    # Verify EASY / HARD difficulty propagates onto SIM3D match
    for diff in ("EASY", "HARD"):
        sim, sfx = play3d.make_match("macho", "hogan", seed=11, headless=True, mode="singles", ai_difficulty=diff)
        assert sim.ai_difficulty == diff and sim.match.ai_difficulty == diff
        for _ in range(15):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
        surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
        hud3d.draw(surf, sim, 1.0, ladder_banner=("WWF HEAVYWEIGHT TITLE", "WRESTLEMANIA", True))
        # Simulate victory card rendering with ladder outcome
        sim.match.mode = "victory"
        sim.match.winner = sim.wrestlers[0]
        sim.match.banner_text = "PINFALL (1-2-3)"
        assert hud3d.draw_result(
            surf, sim, 1.5,
            ladder_outcome={"outcome": "NEW_CHAMPION", "headline": "NEW WWF HEAVYWEIGHT CHAMPION!",
                            "subline": "VICTORY AT WRESTLEMANIA", "is_title": True},
        )
    pygame.quit()
    print("[PASS] 3. Live SIM3D AI difficulty wiring & Championship HUD/Result overlay smoke test")


def test_six_promotion_rings_only():
    from render3d.ring_themes import RING_THEMES, RING_THEME_IDS, ring_logo_path, ring_texture_names, MODELS_DIR
    assert RING_THEME_IDS == ("wwf", "wcw", "nwo", "ecw", "tna", "aew"), f"Unexpected rings: {RING_THEME_IDS}"
    for theme in RING_THEMES:
        tid = theme["id"]
        assert ring_logo_path(tid).exists(), f"Missing ring logo for {tid}"
        for fname in ring_texture_names(tid):
            assert (MODELS_DIR / fname).exists(), f"Missing ring texture {fname}"
    print(f"[PASS] 4. Strictly 6 promotion rings verified with logos & 3D textures: {RING_THEME_IDS}")


def main():
    test_clone_free_rungs_for_every_3d_legend()
    test_full_climb_loss_retry_defenses_and_persistence()
    test_live_match_difficulty_and_hud_smoke()
    test_six_promotion_rings_only()
    print("\nALL 4 WWF TITLE LADDER & 6-RING SELECTION GATES PASSED!")


if __name__ == "__main__":
    main()
