"""WRC12 gate: one shell, the rules booker, Career and Federation depth, save migration, the soak.

Never touches the player's saves: everything runs on in-memory states and temp files.
"""
from __future__ import annotations

import json
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
FIX = ROOT / "tests" / "fixtures" / "saves"


def test_one_shell():
    assert not (ROOT / "src" / "web_app.py").exists() and not (ROOT / "start-browser.bat").exists()
    for py in (ROOT / "src").rglob("*.py"):
        txt = py.read_text(encoding="utf-8", errors="replace")
        assert "import web_app" not in txt and "from web_app" not in txt, py
    assert (ROOT / "archive" / "web_desk" / "README.md").exists()
    print("one shell OK")


def test_rules_booker():
    import federation3d as FED
    import claude_booker
    st = FED.new_federation()
    # a hot singles feud between two free workers is booked onto the next weekly card
    for r in list(st.active_rivalries()):
        st.end_rivalry(r.rivalry_id, "TEST")
    pool = st.roster_ids()
    a, b = [x for x in pool if x not in (st.title_holder("world"), st.title_holder("ic"))][:2]
    assert st.create_rivalry([a], [b], heat=90) is not None, "could not start a rivalry"
    st.show_kind, st.week = "weekly", 1
    card = st.auto_book_card(force=True)
    pairs = [{m.p1, m.p2} for m in card]
    assert {a, b} in pairs, f"the hot feud {a} vs {b} is not on the card: {pairs}"
    # tired wrestlers rest, nobody twice, everyone signed
    for lid in pool[:12]:
        st.fatigue[lid] = 95
    card = st.auto_book_card(force=True)
    workers = [x for m in card if m.mode != "rumble" for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x]
    assert len(workers) == len(set(workers)), workers
    assert all(w in st.contracts for w in workers)
    tired_booked = [w for w in workers if st.fatigue.get(w, 0) >= 70 and w not in
                    {st.title_holder("world"), st.title_holder("ic")} and not any(w in (r.side_a + r.side_b) for r in st.active_rivalries())]
    assert len(tired_booked) <= 1, f"tired wrestlers booked: {tired_booked}"
    # the Claude booker is optional: without a CLI it says so, and the rules booker still books
    real = claude_booker.find_claude_cli
    claude_booker.find_claude_cli = lambda: None
    try:
        sess = claude_booker.ClaudeBookerSession()
        sess.refresh_cli()
        assert not sess.available
    finally:
        claude_booker.find_claude_cli = real
    assert st.auto_book_card(force=True)
    print("rules booker OK")


def test_career_depth():
    import career3d as C3
    import career_depth as CD
    st = C3.create_legend_career(1, "bret", "NORMAL")
    # a storyline runs to its reward
    st.depth["story"] = {"id": "redemption", "beat": 0, "open": 0, "count": 0, "rival": ""}
    st.streak = 0
    ov0 = st.overness
    rng = random.Random(1)
    for _ in range(4):                        # chapters: win 1, win 2, then a 3-match streak
        st.streak += 1
        CD.after_match(st, True, 20.0, "singles", False, "hogan", rng)
    assert st.depth["story"] is None and "redemption" in st.depth["stories_done"] and st.overness > ov0
    # an injury costs attributes in the sim, and rehab halves it
    st.depth["injury"] = {"area": "legs", "name": "BAD KNEE", "weeks": 4, "mods": {"speed": -8}}

    class W:
        power = speed = 1.0
    w1, w2 = W(), W()
    C3.apply_career_modifiers_to_sim(st, None, w1)
    st.depth["injury"] = None
    C3.apply_career_modifiers_to_sim(st, None, w2)
    assert w1.speed < w2.speed, (w1.speed, w2.speed)
    st.depth["injury"] = {"area": "legs", "name": "BAD KNEE", "weeks": 4, "mods": {"speed": -8}}
    assert CD.heal_injury(st) and st.depth["injury"]["weeks"] == 2
    # injuries happen to worn bodies, not fresh ones
    fresh = sum(CD._maybe_injure(_fresh(C3), 50.0, "singles", random.Random(i)) is not None for i in range(300))
    worn = 0
    for i in range(300):
        s2 = _fresh(C3)
        s2.wear_legs = 98.0
        worn += CD._maybe_injure(s2, 95.0, "tables", random.Random(i)) is not None
    assert fresh == 0 and worn > 20, (fresh, worn)
    # contract talks come as a dilemma, and the choice sets the deal
    st.depth["contract"] = {"weeks": CD.OFFER_WEEKS_LEFT + 1, "pay": 300, "brand": "EMPIRE"}
    _, dil = CD.weekly(st, random.Random(2))
    assert dil is not None and dil["kind"] == "contract"
    st.pending_dilemma = dil
    C3.resolve_dilemma(st, 1)
    assert st.depth["contract"]["weeks"] == 26
    # a storyline title shot books a World title match on the next PPV
    st.depth["title_shot"] = True
    st.month, st.week = 6, 4
    card = C3.generate_next_match(st)
    if not st.holds_title("world"):
        assert card.title_id == "world", card.label
    assert [s["label"] for s in CD.title_path(st)][-1] == "DEFEND IT FIVE TIMES"
    # ten simulated years without an error, and the save round-trips
    st = C3.create_legend_career(2, "hogan", "NORMAL")
    rng = random.Random(7)
    for _ in range(480):
        C3.record_career_match_result(st, won=rng.random() < 0.6, stars=rng.uniform(2.5, 4.6),
                                      player_damage_taken=rng.uniform(25, 95))
        if st.pending_dilemma:
            C3.resolve_dilemma(st, rng.randrange(3))
    assert st.year >= 10 and st.depth.get("stories_done")
    again = C3.CareerState.from_dict(json.loads(json.dumps(st.to_dict())))
    assert again.to_dict() == st.to_dict()
    print("career depth OK")


def _fresh(C3):
    s = C3.create_legend_career(3, "macho", "NORMAL")
    s.wear_head = s.wear_torso = s.wear_legs = 0.0
    return s


def test_federation_depth():
    import federation3d as FED
    import fed_depth as FD
    st = FED.new_federation()
    st.sim_all_remaining()
    st.advance_calendar()
    assert len(st.ratings_history) == 1 and 1.0 <= st.ratings_history[0]["tv"] <= 9.9
    # morale feeds match quality
    assert FD.morale_star_mod(st, ["a"]) == 0.0
    st.morale.update({"x": 10, "y": 95})
    assert FD.morale_star_mod(st, ["x"]) < 0 < FD.morale_star_mod(st, ["y"])
    # free agency: sign and release follow the rules
    fa = st.free_agents[0]
    st.budget = 10
    assert not FD.sign(st, fa)[0]
    st.budget = 500000
    assert FD.sign(st, fa)[0] and fa in st.contracts and fa not in st.free_agents
    assert not FD.release(st, st.title_holder("world"))[0]
    assert FD.release(st, fa)[0] and fa in st.free_agents
    # title histories keep the defences of a finished reign
    belt = st.titles["ic"]
    old = belt.holder
    belt.defenses = 3
    new = next(x for x in st.contracts if x not in (old, st.title_holder("world")))
    assert st.assign_title_holder("ic", new)
    reigns = FD.reigns(st, "ic")
    assert reigns[0]["current"] and reigns[0]["holder"] == FED._legend_name(new)
    if len(reigns) > 1:
        assert reigns[1]["defenses"] == 3, reigns[:2]
    print("federation depth OK")


def test_save_migration():
    import save_schema as S
    import federation3d as FED
    import career3d as C3
    import title_ladder3d as TL
    import match_rating as MR
    tmp = Path(tempfile.mkdtemp(prefix="wrc12_saves_"))
    fixtures = sorted(FIX.glob("*.json"))
    assert len(fixtures) >= 5, fixtures
    for f in fixtures:
        raw = json.loads(f.read_text(encoding="utf-8"))
        kind = f.name.split("_")[0]
        kind = {"title": "title_ladder", "match": "match_records"}.get(kind, kind)
        if kind == "federation":
            st = FED.FederationState.from_dict(raw)
            out = st.to_dict()
            assert out["version"] == S.CURRENT["federation"] and st.card and st.titles.get("world")
            st.sim_all_remaining()
            st.advance_calendar()                 # an old save plays on: contracts appear
            assert st.contracts and st.ratings_history
        elif kind == "career":
            st = C3.CareerState.from_dict(raw)
            assert st.to_dict()["version"] == S.CURRENT["career"] and st.player_id
            C3.record_career_match_result(st, won=True, stars=3.5)
        elif kind == "title_ladder":
            p = tmp / f.name
            shutil.copy(f, p)
            store = TL.TitleLadderStore(p)
            store.load()
            assert store.active_run is not None, f.name
        elif kind == "match_records":
            ms = MR.MatchRecordsStore()
            assert ms.load(str(f)), f.name
        else:
            raise AssertionError(f"fixture of unknown kind: {f.name}")
        print("  loads:", f.name)
    try:
        S.migrate("federation", {"version": 99})
        raise AssertionError("a save from a newer game was accepted")
    except S.NewerSaveError:
        pass
    print("save migration OK")


def test_ten_year_soak():
    import fed_soak
    rep = fed_soak.soak(10)
    for y in rep["years"]:
        print("  ", y)
    assert not rep["problems"], rep["problems"][:10]
    assert rep["shows"] >= 600
    assert all(y["budget"] > 0 for y in rep["years"][-3:]), "the promotion went broke"
    assert all(10 <= y["won_nights"] <= 58 for y in rep["years"]), "the ratings war is one-sided"
    print("soak OK")


if __name__ == "__main__":
    test_one_shell()
    test_rules_booker()
    test_career_depth()
    test_federation_depth()
    test_save_migration()
    test_ten_year_soak()
    print("WRC12 passed")
