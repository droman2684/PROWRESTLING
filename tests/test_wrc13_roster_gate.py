"""WRC13 gate: one roster source, the roster editor, create-a-wrestler on a live rig, import / export.

A created wrestler has to work everywhere: in every match type (CPU vs CPU, headless), in Career and in
the Federation, on the Exhibition select, and drawn on their legend's rig in their own attire (playbot,
title screen to result). Runs in its own roster folder (FPSPW_ROSTER_DIR): the player's created
wrestlers and edits are never read or written.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.pop("FPSPW_FULL_ROSTER", None)
os.environ["FPSPW_ROSTER_DIR"] = os.environ.get("FPSPW_ROSTER_DIR") or tempfile.mkdtemp(prefix="wrc13_roster_")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _fresh_dir() -> Path:
    d = Path(tempfile.mkdtemp(prefix="wrc13_roster_", dir=os.environ["FPSPW_ROSTER_DIR"]))
    os.environ["FPSPW_ROSTER_DIR"] = str(d)
    import roster_store as RS
    RS.reset_cache()
    return d


def one_source(cid: str) -> None:
    print("[13.1] One roster source")
    import roster
    import roster_store as RS
    from render3d import live_rig
    ids = roster.game_ids()
    legends = roster.three_d_ids()
    check(ids[:len(legends)] == legends and cid in ids and len(ids) == len(legends) + len(RS.created_ids()),
          f"game_ids = {len(legends)} rigged legends + {len(RS.created_ids())} created")
    no_rig = [i for i in ids if not (live_rig.LIVE_DIR / f"{live_rig.ALIASES.get(i, i)}.npz").exists()]
    check(not no_rig, f"every wrestler on the roster has a live rig {no_rig[:4]} (the figure fallback is unreachable)")
    stored = [r["id"] for r in roster.FULL_ROSTER if r["id"] not in legends]
    check(not set(stored) & set(ids), f"legends without a rig ({len(stored)}) stay stored")
    import career3d as C3
    import federation3d as FED
    import claude_booker as CB
    import play3d
    check(cid in C3._all_opponent_ids("hogan"), "Career draws opponents from it")
    fed = FED.new_federation()
    check(cid in fed.roster_ids() or cid in fed.free_agents, "a new Federation draws its roster from it")
    check(RS.current(cid)["name"] in CB.build_booker_prompt(fed, "book a show"), "the Claude booker's roster lists them")
    import inspect
    check("game_ids" in inspect.getsource(play3d.match_cfg), "Exhibition partners and Rumble fill come from it")
    import exhibition3d as EX
    check("roster.game_ids()" in inspect.getsource(EX._setup), "the Exhibition select is built from it")


def editor(cid: str) -> None:
    print("[13.2] Roster editor")
    import roster
    import ratings
    import roster_store as RS
    RS.edit(cid, "ratings", [91, 72, 85, 88, 77, 82, 95])
    RS.edit(cid, "nickname", "The Gate Keeper")
    RS.edit(cid, "alignment", "heel")
    check(RS.current(cid)["ratings"] == [91, 72, 85, 88, 77, 82, 95], "created wrestler's ratings are exact")
    check(ratings.get_ratings(cid).pwr == 91 and roster.ROSTER_BY_ID[cid]["alignment"] == "heel",
          "edits reach the sim's ratings and the roster entry")
    shipped = ratings.get_ratings("bret")
    RS.edit("bret", "name", "Bret Test")
    RS.edit("bret", "ratings", [70] * 7)
    RS.edit("bret", "attire_rgb", [40, 110, 230])
    check(roster.ROSTER_BY_ID["bret"]["name"] == "BRET TEST" and ratings.get_ratings("bret").pwr == 70,
          "a legend's edits apply")
    ov = json.loads(RS.overrides_path().read_text(encoding="utf-8"))
    check(ov["bret"]["ratings"] == [70] * 7 and RS.overrides_path().parent == Path(os.environ["FPSPW_ROSTER_DIR"]),
          "legend edits are saved apart from the shipped roster, in the roster folder")
    # a fresh process sees the edits and the created wrestler
    code = ("import sys; sys.path.insert(0, 'src'); import roster, ratings, roster_store as RS; RS.register_all();"
            f"print(roster.ROSTER_BY_ID['bret']['name'], ratings.get_ratings('bret').pwr, '{cid}' in roster.game_ids())")
    out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True,
                         env=dict(os.environ)).stdout.strip().splitlines()[-1:]
    check(out == ["BRET TEST 70 True"], f"edits and created wrestlers load on the next start ({out})")
    RS.reset_legend("bret")
    check(roster.ROSTER_BY_ID["bret"]["name"] == "BRET HART" and ratings.get_ratings("bret") == shipped
          and "attire_rgb" not in roster.ROSTER_BY_ID["bret"], "reset puts the legend back exactly")


def attire_on_rig(cid: str) -> None:
    print("[13.3] Create-a-wrestler on the live rig")
    import numpy as np
    import pygame
    import roster
    from render3d import attire, live_rig
    base = roster.ROSTER_BY_ID[cid]["base_legend"]
    check(live_rig.ALIASES.get(cid) == base and live_rig.get_live_rig(cid) is live_rig.get_live_rig(base),
          f"they wear the {base} rig (skeleton, mesh, clips)")
    src = pygame.image.load(str(live_rig.LIVE_DIR / f"{base}_tex0.png"))
    mine = live_rig._attire_texture(cid)

    def arr(s):
        w, h = s.get_size()
        return np.frombuffer(pygame.image.tobytes(s, "RGBA"), dtype=np.uint8).reshape(h, w, 4)
    a, b = arr(src), arr(mine)
    gear = attire.gear_mask(a)
    skin = attire.skin_mask(a[..., :3])
    want = np.array(roster.ROSTER_BY_ID[cid]["attire_rgb"], dtype=np.float32)
    got = b[gear][:, :3].astype(np.float32)
    hue_ok = np.mean(np.argmax(got, axis=1) == int(np.argmax(want)))
    check(gear.mean() > 0.01 and hue_ok > 0.9, f"their gear takes the attire colour ({gear.mean():.1%} of the texture, {hue_ok:.0%} on hue)")
    check(np.array_equal(a[skin & ~gear], b[skin & ~gear]), "skin is untouched")
    check(any(live_rig.LIVE_CACHE_DIR.glob(f"attire_{base}_*.png")), "the recoloured texture is cached")


def import_export(cid: str) -> None:
    print("[13.4] Import / export")
    import roster
    import roster_store as RS
    p = RS.export_wrestler(cid)
    doc = json.loads(p.read_text(encoding="utf-8"))
    check(doc["format"] == RS.EXPORT_FORMAT and doc["kind"] == "created" and p.parent.name == "exports",
          f"export writes {p.name}")
    nid = RS.import_wrestler(p)
    check(nid != cid and RS.current(nid)["ratings"] == RS.current(cid)["ratings"]
          and RS.current(nid)["attire_rgb"] == RS.current(cid)["attire_rgb"], f"import makes a new wrestler ({nid}) with the same data")
    RS.edit("hbk", "finisher", "Gate Kick")
    q = RS.export_wrestler("hbk")
    RS.reset_legend("hbk")
    check(RS.import_wrestler(q) == "hbk" and roster.ROSTER_BY_ID["hbk"]["finisher"] == "GATE KICK",
          "a legend's file brings back that legend's edits")
    RS.reset_legend("hbk")
    bad = Path(tempfile.mkdtemp()) / "bad.wrestler.json"
    for body, why in (("not json", "not a wrestler file"), (json.dumps({"format": "x"}), "not a wrestler file"),
                      (json.dumps({"format": RS.EXPORT_FORMAT, "version": 99, "kind": "created"}), "newer"),
                      (json.dumps({"format": RS.EXPORT_FORMAT, "version": 1, "kind": "created",
                                   "profile": {"name": "X", "base_legend": "austin"}}), "rig")):
        bad.write_text(body, encoding="utf-8")
        try:
            RS.import_wrestler(bad)
            check(False, f"refused: {why}")
        except ValueError as e:
            check(why in str(e), f"refused: {why} ({e})")
    check(RS.delete_wrestler(nid) and nid not in roster.game_ids(), "delete removes them from the roster")


def every_match_type(cid: str) -> None:
    print("[gate] The created wrestler in every match type")
    import match_harness as MH
    MH.setup()
    from render3d import sim_bridge as SB
    import roster
    SB.LIVE_LEGENDS.update(roster.game_ids())
    for mode in MH.EXHIBITION_MODES + MH.MULTI_MAN_MODES:
        r = MH.play(mode, 1, cid, "undertaker")
        import play3d  # noqa: F401
        check(r["decided"], f"{mode:9s} decided in {r['game_min']:.1f} min ({r['how'][:40]})")


def career_and_federation(cid: str) -> None:
    print("[gate] Career and Federation")
    import career3d as C3
    import federation3d as FED
    import match_harness as MH
    st = C3.create_legend_career(1, "hogan", "NORMAL")
    r = MH.play("singles", 3, st.player_id, cid)
    check(r["decided"], "a Career match against the created wrestler is decided")
    won = r["winner"] == st.player_id
    C3.record_career_match_result(st, won=won, stars=3.5)
    again = C3.CareerState.from_dict(json.loads(json.dumps(st.to_dict())))
    check(again.to_dict() == st.to_dict(), "and the Career records it and saves")
    fed = FED.new_federation()
    if cid not in fed.contracts:
        import fed_depth as FD
        fed.budget = 10 ** 6
        FD.sign(fed, cid)
    booked = False
    for _ in range(24):
        booked |= any(cid in (m.p1, m.p2, m.p1_partner, m.p2_partner) for m in fed.card)
        fed.sim_all_remaining()
        fed.advance_calendar()
    check(cid in fed.contracts and booked, "the Federation signs and books them")


def bots() -> None:
    print("[gate] Playbot: create in the editor, then play as them (live rig, own attire)")
    env = dict(os.environ)
    env.pop("SDL_VIDEODRIVER", None)                     # the game needs a real (off-screen) window
    out = Path(tempfile.mkdtemp(prefix="wrc13_bot_"))
    for sc in ("menus_fresh", "create_wrestler:singles", "create_wrestler:tag"):
        env["FPSPW_ROSTER_DIR"] = tempfile.mkdtemp(prefix="wrc13_bot_roster_")
        p = subprocess.run([sys.executable, str(ROOT / "tools" / "playbot.py"), "--one", sc, "--out", str(out)],
                           cwd=str(ROOT), capture_output=True, text=True, env=env, timeout=1500)
        line = next((ln for ln in p.stdout.splitlines() if ln.startswith("PLAYBOT_RESULT ")), None)
        res = json.loads(line[len("PLAYBOT_RESULT "):]) if line else {"ok": False, "error": p.stderr[-800:]}
        if sc == "menus_fresh":
            check(res.get("ok") and res.get("controls_opened"), f"SETTINGS, CONTROLS and ROSTER open from the title {res.get('error') or ''}")
        else:
            ok = res.get("ok") and str(res.get("created", "")).startswith("caw_") and res.get("created") in res.get("in_match", [])
            check(bool(ok and res.get("winner")), f"{sc}: {res.get('created')} on the {res.get('base')} rig played to a result "
                                                   f"({res.get('winner')}) {res.get('error') or ''}")


def main() -> int:
    import pygame
    pygame.init()
    pygame.display.set_mode((64, 64))
    _fresh_dir()
    import roster_store as RS
    cid = RS.create_wrestler("Gate Crasher", "vader", attire_rgb=(40, 160, 70))
    one_source(cid)
    editor(cid)
    attire_on_rig(cid)
    import_export(cid)
    every_match_type(cid)
    career_and_federation(cid)
    if "--no-bots" not in sys.argv:
        bots()
    print()
    if FAILS:
        print(f"WRC13 GATE: {len(FAILS)} FAILURE(S)")
        for f in FAILS:
            print("  -", f)
        return 1
    print("WRC13 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
