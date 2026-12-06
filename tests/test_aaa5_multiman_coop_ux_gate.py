"""AAA-5 Gate: Local 2P/4P Multiplayer, Controller Menu UX, Multi-Man Modes, KOTR & 3 Title Ladders."""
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


class _FakePad:
    def __init__(self, ax0=0.0, ax1=0.0, lt=0.0, rt=0.0):
        self.axes = [ax0, ax1, 0.0, 0.0, lt, rt]

    def get_numaxes(self):
        return len(self.axes)

    def get_axis(self, i):
        return self.axes[i]


def test_aaa5_multiman_coop_ux() -> None:
    pygame.init()
    import play3d
    import prototype as PR
    import title_ladder3d as TL
    from multiplayer3d import (
        ControlsConfig,
        LocalMultiplayerHub,
        MenuStickRepeater,
        cycle_control_mode,
        CONTROL_MODES,
    )
    from multiman3d import KOTRBracket

    PR.install()

    # 1. Local Multiplayer Hub + P2 Human Match + Control Mode cycling + ControlsConfig JSON save/load
    assert cycle_control_mode("1P_CPU", 1) == "1P_2P"
    assert cycle_control_mode("1P_2P", 1) == "2P_COOP_TAG"
    assert cycle_control_mode("2P_COOP_TAG", 1) == "CPU_CPU"
    assert len(CONTROL_MODES) == 4

    hub = LocalMultiplayerHub()
    assert hub.p2_action_for_key(pygame.K_u) == "A"
    assert hub.p2_action_for_key(pygame.K_p) == "X"

    sim_2p, _ = play3d.make_match("hogan", "macho", 51, headless=True, mode="singles", p2_is_human=True)
    assert sim_2p.wrestlers[0].control == "P1" and sim_2p.wrestlers[1].control == "P2"

    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "controls.json"
        cfg = ControlsConfig()
        assert cfg.rebind("A", pygame.K_j) is True
        cfg.save(cp)
        cfg2 = ControlsConfig.load(cp)
        assert cfg2.A == pygame.K_j
        cfg2.reset_defaults()
        assert cfg2.A == pygame.K_z

    # 2. Left-stick MenuStickRepeater + LT/RT Federation tab switch
    rep = MenuStickRepeater()
    pad = _FakePad(ax0=0.85, ax1=0.0, lt=0.0, rt=0.8)
    first = rep.poll(pad, 0.016)
    assert "right" in first and "tab_next" in first
    mid = rep.poll(pad, 0.10)
    assert "right" not in mid and "tab_next" not in mid  # debounced!
    again = rep.poll(pad, 0.25)
    assert "right" in again

    # 3. Triple Threat & Fatal 4-Way (simultaneous active fighters, No DQ)
    sim_tt, sfx_tt = play3d.make_match("hogan", "macho", 52, headless=True, mode="triple")
    assert sim_tt.match_mode == "TRIPLE THREAT"
    assert len(sim_tt.wrestlers) == 3 and not sim_tt.rules.dq_enabled
    assert len(sim_tt.mode3d.multiman.active_fighters(sim_tt)) == 3

    sim_f4, _ = play3d.make_match("hogan", "macho", 53, headless=True, mode="fatal4")
    assert sim_f4.match_mode == "FATAL 4-WAY" and len(sim_f4.wrestlers) == 4
    assert len(sim_f4.mode3d.multiman.active_fighters(sim_f4)) == 4

    # 4. Elimination Chamber (6-man cage, 2 active + 4 pods opening on timer, elimination -> sole survivor)
    sim_ec, sfx_ec = play3d.make_match("hogan", "macho", 54, headless=True, mode="chamber")
    ec = sim_ec.mode3d.multiman
    assert sim_ec.ring.steel_cage is True and len(sim_ec.wrestlers) == 6
    assert len(ec.active_fighters(sim_ec)) == 2 and len(ec.pods_queue) == 4
    ec.step(sim_ec, 26.0, sfx_ec)
    assert len(ec.active_fighters(sim_ec)) == 3 and len(ec.pods_queue) == 3
    for _ in range(3):
        ec.step(sim_ec, 26.0, sfx_ec)
    assert len(ec.pods_queue) == 0
    for w in sim_ec.wrestlers[1:]:
        ec.eliminate(sim_ec, w, sfx_ec)
    assert sim_ec.match.is_victory and sim_ec.match.winner is sim_ec.wrestlers[0]

    # 5. Survivor Series 4v4 Elimination Tag & WarGames Match Beyond
    sim_ss, sfx_ss = play3d.make_match("hogan", "macho", 55, headless=True, mode="survivor")
    ss = sim_ss.mode3d.multiman
    assert len(sim_ss.wrestlers) == 8
    t1_members = [w for w in sim_ss.wrestlers if w.team_id == 1]
    for w in t1_members:
        ss.eliminate(sim_ss, w, sfx_ss)
    assert sim_ss.match.is_victory

    sim_wg, sfx_wg = play3d.make_match("hogan", "macho", 56, headless=True, mode="wargames")
    wg = sim_wg.mode3d.multiman
    assert wg.match_beyond is False
    for _ in range(4):
        wg.step(sim_wg, 26.0, sfx_wg)
    assert wg.match_beyond is True

    # 6. 8-Man King of the Ring Tournament Bracket (full tournament + JSON round-trip)
    entrants = ["hogan", "macho", "bret", "hbk", "undertaker", "vader", "perfect", "dibiase"]
    kotr = KOTRBracket(entrants, player_id="bret")
    while kotr.next_playable() is not None:
        m = kotr.next_playable()
        kotr.sim_match(m.round_idx, m.slot_idx, seed=1993)
    assert kotr.king in entrants
    kotr2 = KOTRBracket.from_dict(kotr.to_dict())
    assert kotr2.king == kotr.king

    # 7. 3 Selectable Title Ladders (World, IC, Tag) with LEGEND difficulty & varied stipulations
    assert set(TL.LADDER_DIVISIONS.keys()) == {"world", "ic", "tag"}
    ic_rungs = TL.build_rungs("bret", entrants, division="ic")
    tag_rungs = TL.build_rungs("hogan", entrants, division="tag")
    assert ic_rungs[-1]["mode"] == "ladder" and ic_rungs[-1]["diff"] == "LEGEND"
    assert tag_rungs[-1]["mode"] == "tag" and tag_rungs[-1]["diff"] == "LEGEND"

    print(f"AAA-5 LOCAL 2P/4P, CONTROLLER UX, MULTI-MAN MODES & KOTR GATE PASSED! (KOTR King={kotr.king})")


if __name__ == "__main__":
    test_aaa5_multiman_coop_ux()
