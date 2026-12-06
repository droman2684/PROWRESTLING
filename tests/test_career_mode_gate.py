"""Career Mode Gate: Verifies WWF Intercontinental & WWF World Heavyweight Championship Ladders,
clone-free 24-legend ladder building, save/load persistence, Double-Champion & Title Defense flows,
MatchSimulation launch configs, and renders 3 full 1280x720 visual proof captures!
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
OUT_DIR = Path(
    os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        str(ROOT / "research" / "wrestlefest_audit" / "evidence" / "career_mode"),
    )
)
sys.path.insert(0, str(SRC))

import pygame  # noqa: E402
from career_mode import CAREER_LADDER_ORDER, CAREER_LADDERS, CareerHubScreen, CareerState  # noqa: E402
import main as gm  # noqa: E402
from ring import RING_THEME_SPECS  # noqa: E402
from roster import ROSTER, ROSTER_BY_ID  # noqa: E402
from select_screen import MATCH_MODES, WrestlerSelectScreen  # noqa: E402
from sprite_32bit import load_32bit_portraits  # noqa: E402


class DummySFX:
    def play(self, *args, **kwargs) -> None:
        pass

    def play_bell_start(self) -> None:
        pass

    def play_bell_finish(self) -> None:
        pass

    def play_crowd_pop(self, *args, **kwargs) -> None:
        pass

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def test_career_ladders_and_persistence() -> None:
    # 1. All 24 Legends generate clone-free, 6-unique-opponent ladders for BOTH IC & WORLD titles!
    for entry in ROSTER:
        pid = entry["id"]
        cs = CareerState()
        cs.new_career(pid, "IC", "MASH")
        for lk in CAREER_LADDER_ORDER:
            opps = cs.ladders[lk]["opponents"]
            assert len(opps) == 6, f"{pid}/{lk} expected 6 opponents"
            assert pid not in opps, f"{pid} faced clone in {lk} ladder!"
            assert len(set(opps)) == 6, f"{pid}/{lk} had duplicate opponents: {opps}"
            for rung in CAREER_LADDERS[lk]["rungs"]:
                assert rung["arena"] in RING_THEME_SPECS, f"Invalid arena {rung['arena']}"
    print("[CAREER 1/6] All 24 Legends generate clone-free 6-rung IC & World Heavyweight Ladders: PASS!")

    # 2. Full 6-rung WWF Intercontinental Championship climb + loss retry handling!
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        cs = CareerState(save_p)
        cs.new_career("hbk", "IC", "MASH")
        # Win rungs 1..3
        for expected_rung in range(3):
            cfg = cs.build_next_match_cfg()
            assert cfg["career_meta"]["rung_idx"] == expected_rung
            res = cs.record_match_result(True, cfg["career_meta"])
            assert res["won"] and not res["crowned_champion"]
        assert cs.ladders["IC"]["rung"] == 3 and cs.wins == 3 and cs.streak == 3

        # Lose on rung 4 -> stays on rung 4, streak resets cleanly, loss counted!
        cfg_loss = cs.build_next_match_cfg()
        res_l = cs.record_match_result(False, cfg_loss["career_meta"])
        assert not res_l["won"] and cs.ladders["IC"]["rung"] == 3 and cs.losses == 1 and cs.streak == 0

        # Win rungs 4, 5, 6 -> Crowned WWF Intercontinental Champion!
        for _ in range(3):
            cfg = cs.build_next_match_cfg()
            res = cs.record_match_result(True, cfg["career_meta"])
        assert res["crowned_champion"] and cs.ladders["IC"]["champion"] and not cs.is_double_champion
        print("[CAREER 2/6] WWF Intercontinental 6-Rung Climb, Loss Retry & Championship Crowning: PASS!")

        # 3. Switch to WWF World Heavyweight Ladder -> Climb to Double Champion + Title Defense + Title Loss!
        cs.switch_ladder("WORLD")
        assert cs.active_ladder == "WORLD"
        for _ in range(6):
            cfg = cs.build_next_match_cfg()
            res = cs.record_match_result(True, cfg["career_meta"])
        assert res["crowned_champion"] and res["double_champion"] and cs.is_double_champion

        # Defend World Title twice, then drop a defense -> returns cleanly to Rung 6 rematch!
        for exp_def in (1, 2):
            cfg_d = cs.build_next_match_cfg()
            assert cfg_d["career_meta"]["is_defense"]
            res_d = cs.record_match_result(True, cfg_d["career_meta"])
            assert res_d["defense_won"] and cs.ladders["WORLD"]["defenses"] == exp_def
        cfg_dl = cs.build_next_match_cfg()
        res_dl = cs.record_match_result(False, cfg_dl["career_meta"])
        assert res_dl["title_lost"] and not cs.ladders["WORLD"]["champion"] and cs.ladders["WORLD"]["rung"] == 5
        # Win rematch -> Reclaim World Title & Double Champion status!
        res_rec = cs.record_match_result(True, cs.build_next_match_cfg()["career_meta"])
        assert res_rec["crowned_champion"] and cs.is_double_champion
        print("[CAREER 3/6] WWF World Heavyweight Climb, Double Champion & Title Defense / Reclaim: PASS!")

        # 4. Persistent JSON save & clean reload verification!
        cs2 = CareerState(save_p)
        assert cs2.load()
        assert cs2.player_id == "hbk" and cs2.wins == cs.wins and cs2.losses == cs.losses
        assert cs2.is_double_champion and cs2.ladders["WORLD"]["defenses"] == 2
        assert cs2.ladders["IC"]["opponents"] == cs.ladders["IC"]["opponents"]
        print("[CAREER 4/6] Persistent JSON Save & Reload Integrity: PASS!")

    # 5. Live MatchSimulation launch verification across IC & World stipulations + arenas!
    sfx = DummySFX()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=55, load_assets=False, fixed_seed=55)
    cs_sim = CareerState()
    cs_sim.new_career("bret", "IC", "MASH")
    for r_i in range(6):
        cs_sim.ladders["IC"]["rung"] = r_i
        cfg = cs_sim.build_next_match_cfg()
        sim.start_match(cfg, sfx, seed=55 + r_i)
        assert sim.career_meta is not None and sim.ring.theme == cfg["ring_theme"]
        sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    cs_sim.switch_ladder("WORLD")
    for r_i in range(6):
        cs_sim.ladders["WORLD"]["rung"] = r_i
        cfg = cs_sim.build_next_match_cfg()
        sim.start_match(cfg, sfx, seed=75 + r_i)
        assert sim.career_meta is not None and sim.ring.theme == cfg["ring_theme"]
        sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    print("[CAREER 5/6] Live MatchSimulation Launch across All 12 IC & World Ladder Rungs (All Modes/Arenas): PASS!")


def render_career_visual_proofs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))
    portraits = load_32bit_portraits(str(ASSETS))
    surf = pygame.Surface((WINDOW_W := 1280, WINDOW_H := 720))

    # PROOF 1: WrestlerSelectScreen configured for CAREER Mode (Step 2 Belt Preview + Title Ladder selector!)
    cs_demo = CareerState()
    cs_demo.new_career("bret", "IC", "MASH")
    cs_demo.wins, cs_demo.losses, cs_demo.streak, cs_demo.best_streak = 3, 0, 3, 3
    cs_demo.ladders["IC"]["rung"] = 3
    cs_demo.last_result = "DEFEATED RICK RUDE! ADVANCED TO RUNG 4/6!"

    sel = WrestlerSelectScreen(portraits, p2_is_human=False, career_state=cs_demo)
    sel.match_mode_idx = MATCH_MODES.index("CAREER")
    sel.career_ladder_idx = 1  # Show Winged Eagle preview!
    sel.career_continue = True
    sel.active_step = 1
    sel.draw(surf, pad_count=1)
    pygame.image.save(surf, str(OUT_DIR / "career_1_select_screen.png"))

    # Verify SelectScreen confirm returns valid CAREER launch dict cleanly
    sel.active_step = 3
    res_sel = sel.confirm()
    assert res_sel is not None and res_sel["match_mode"] == "CAREER" and res_sel["career_continue"]

    # PROOF 2: Career Hub — Bret Hart mid-climb (Rung 4/6) on WWF Intercontinental Championship Ladder!
    hub = CareerHubScreen(portraits, cs_demo)
    hub.draw(surf)
    pygame.image.save(surf, str(OUT_DIR / "career_2_ic_ladder_hub.png"))

    # PROOF 3: Career Hub — Shawn Michaels as DOUBLE CHAMPION on WWF World Heavyweight Championship Ladder!
    cs_champ = CareerState()
    cs_champ.new_career("hbk", "WORLD", "MASH")
    cs_champ.wins, cs_champ.losses, cs_champ.streak, cs_champ.best_streak = 15, 1, 11, 11
    cs_champ.ladders["IC"]["rung"] = 6
    cs_champ.ladders["IC"]["champion"] = True
    cs_champ.ladders["IC"]["defenses"] = 2
    cs_champ.ladders["WORLD"]["rung"] = 6
    cs_champ.ladders["WORLD"]["champion"] = True
    cs_champ.ladders["WORLD"]["defenses"] = 3
    cs_champ.last_result = "DOUBLE CHAMPION!! SHAWN MICHAELS HOLDS BOTH WWF BELTS! (3 WORLD DEFENSES)"
    hub2 = CareerHubScreen(portraits, cs_champ)
    hub2.draw(surf)
    pygame.image.save(surf, str(OUT_DIR / "career_3_world_double_champ_hub.png"))

    print(f"[CAREER 6/6] Saved 3 full 1280x720 Career Mode visual proofs -> {OUT_DIR}: PASS!")


if __name__ == "__main__":
    test_career_ladders_and_persistence()
    render_career_visual_proofs()
    print("\n=== ALL 6 CAREER MODE GATE CHECKS PASSED! ===")
