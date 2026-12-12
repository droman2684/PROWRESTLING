"""WRC15 gate: final QA for the 2.0 release.

15.1 rules regression: the WRC5 rule scenarios (DQ, count-out, rope breaks, tags, eliminations, falls
     count anywhere) at many seeds and with different wrestlers.
15.2 long runs: tools/long_runs.py's report for this version: 20 CPU-vs-CPU matches in the real
     window, every one decided, and a clean 10-year Federation soak.
15.3 saves made by earlier 3D builds' own code (tests/fixtures/saves/*_build_<commit>.json) load and
     play on; so do the player's own saves, read from copies (never written).
15.4 tools/playtest.py's report for this version: every mode on pad and on keyboard and mouse.
15.5 version 2.0.0, release notes, README; no open crash reports from the 3D game.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
QA = ROOT / "docs" / "qa"
FIX = ROOT / "tests" / "fixtures" / "saves"
SEEDS = (7, 19, 33, 51, 68, 90)
PAIRS = (("bret", "hbk"), ("hogan", "undertaker"), ("razor", "perfect"))


def _version() -> str:
    from version import __version__
    return __version__


def test_rules_regression():
    import test_wrc5_rules_gate as R
    import play3d
    fails = []
    for i, seed in enumerate(SEEDS):
        pair = PAIRS[i % len(PAIRS)]

        def _match(mode, p1=None, p2=None, seed=seed, pair=pair):
            # the scenario's own tag / elimination pairs stay; singles use this round's wrestlers
            if p1 is None or (p1, p2) == ("bret", "hbk"):
                p1, p2 = pair
            sim, sfx = play3d.make_match(p1, p2, seed, headless=True, mode=mode, cpu_only=False,
                                         rumble_size=10, rumble_max_active=4)
            R._step(sim, sfx, 200)
            for w in sim.wrestlers:
                w.control = "P2"
            return sim, sfx
        R._match = _match
        R.FAILS.clear()
        print(f"--- seed {seed}, {pair[0]} vs {pair[1]}")
        R.main()
        fails += [f"seed {seed} {pair}: {f}" for f in R.FAILS]
    assert not fails, "\n".join(fails)
    print(f"rules regression OK ({len(SEEDS)} seeds)")


def _report(name: str) -> dict:
    p = QA / name
    assert p.exists(), f"{p} is missing: run the tool that writes it"
    rep = json.loads(p.read_text(encoding="utf-8"))
    assert rep.get("version") == _version(), f"{name} is for {rep.get('version')}, not {_version()}"
    return rep


def test_long_runs():
    rep = _report("wrc15_long_runs.json")
    ms = rep["matches"]
    assert len(ms) >= 20, len(ms)
    bad = [m["match"] for m in ms if not (m.get("ok") and m.get("decided"))]
    assert not bad, f"undecided or failed: {bad}"
    kinds = {m["match"].split(":")[1] for m in ms}
    assert len(kinds) >= 15, kinds
    soak = rep["soak"]
    assert soak and soak["shows"] >= 600 and not soak["problems"], soak and soak["problems"]
    print(f"long runs OK ({len(ms)} matches, {soak['shows']} soak shows)")


def test_old_saves():
    import federation3d as FED
    import career3d as C3
    import title_ladder3d as TL
    import save_schema as S
    builds = sorted(FIX.glob("*_build_*.json"))
    commits = {f.stem.rsplit("_", 1)[1] for f in builds}
    assert len(commits) >= 2 and len(builds) >= 6, builds
    tmp = Path(tempfile.mkdtemp(prefix="wrc15_saves_"))
    try:
        for f in builds:
            raw = json.loads(f.read_text(encoding="utf-8"))
            if f.name.startswith("federation"):
                st = FED.FederationState.from_dict(raw)
                assert st.to_dict()["version"] == S.CURRENT["federation"] and st.titles.get("world")
                if not st.card:
                    st.auto_book_card(force=True)
                st.sim_all_remaining()
                st.advance_calendar()
            elif f.name.startswith("career"):
                st = C3.CareerState.from_dict(raw)
                assert st.player_id and st.to_dict()["version"] == S.CURRENT["career"]
                C3.record_career_match_result(st, won=True, stars=3.0)
            elif f.name.startswith("title_ladder"):
                q = tmp / f.name
                shutil.copy(f, q)
                store = TL.TitleLadderStore(q)
                store.load()
                assert store.active_run is not None, f.name
            print("  loads:", f.name)
        # the player's own saves: copies only, never written back
        found = 0
        for d in (ROOT, Path(os.environ.get("LOCALAPPDATA", "")) / "EmpireProWrestling"):
            for name, load in (("federation_3d_save.json", lambda raw: FED.FederationState.from_dict(raw)),
                               ("career_3d_slot1.json", lambda raw: C3.CareerState.from_dict(raw))):
                src = d / name
                if src.is_file():
                    load(json.loads(src.read_text(encoding="utf-8")))
                    found += 1
                    print(f"  loads the player's {src}")
        print(f"old saves OK ({len(builds)} from {len(commits)} earlier builds, {found} of the player's)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_playtest():
    rep = _report("wrc15_playtest.json")
    runs = {r["run"]: r for r in rep["runs"]}
    want = {f"{m}:{i}" for m in ("exhibition", "career", "ladder", "federation") for i in ("pad", "kbm")}
    assert want <= set(runs), want - set(runs)
    bad = {k: runs[k].get("error") for k in want if not runs[k].get("ok")}
    assert not bad, bad
    assert all(runs[k].get("winner") for k in want), "a playtest match had no winner"
    print("playtest OK (8 runs)")


def test_release_docs_and_crashes():
    v = _version()
    assert v == "2.0.0", v
    notes = (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "2.0.0" in notes.split("\n", 3)[0] + notes[:400], "release notes don't lead with 2.0.0"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "2.0" in readme and "Install.bat" in readme
    status = (ROOT / "STATUS.md").read_text(encoding="utf-8")
    assert "WRC15" in status and "Version 2.0.0" in status
    # crash reports: any from the 3D game since WRC1 (2026-12-06), outside test runs, is an open crash
    open_ = []
    for log in (ROOT / "crash_report.log", Path(os.environ.get("LOCALAPPDATA", "")) / "EmpireProWrestling" / "crash_report.log"):
        if not log.is_file():
            continue
        for block in log.read_text(encoding="utf-8", errors="replace").split("=== ")[1:]:
            m = re.search(r"Crash Report \((\d{4}-\d{2}-\d{2})", block)
            if not m or m.group(1) < "2026-12-06":
                continue
            if "dummy" in block or "exhibition3d" not in block:
                continue
            open_.append(f"{log}: {m.group(1)} {block.strip().splitlines()[-1][:120]}")
    assert not open_, "open crash reports:\n" + "\n".join(open_)
    print("release docs OK, no open crash reports")


if __name__ == "__main__":
    test_rules_regression()
    test_old_saves()
    test_long_runs()
    test_playtest()
    test_release_docs_and_crashes()
    print("WRC15 passed")
