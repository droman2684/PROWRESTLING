"""WRC32 gate: a match runs in passages - set him up, then the big move, then it is his turn.

  rules   the set-up moves have an animation and leave both men up; X gives one until he is set up, then a big
          move; a big move spends the set-up and gives the other man a head start in the next lock-up
  flow    over casual NORMAL matches: at most 7.8 falls a minute (it was 9), 2-6 set-up moves to a big move, and
          each man lands big moves (neither has more than 85 % of them)
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))
BAD = []


def check(ok, what) -> None:
    print(f"  {'PASS' if ok else 'FAIL'} {what}")
    if not ok:
        BAD.append(what)


def match(seed: int):
    """One casual NORMAL match: (counts, minutes)."""
    import difficulty_bench as DB
    DB._setup()
    import match_flow as MF
    import play3d
    c, down, keep = Counter(), {}, {}
    after, mk = MF.after_move, play3d.make_match

    def f_after(atk, vic, name):
        side = "cpu" if atk.control == "CPU" else "me"
        c["setup"] += name in MF.STANDING
        c["big"] += bool(vic.__dict__.get("flow_big"))
        c["big_" + side] += bool(vic.__dict__.get("flow_big"))
        return after(atk, vic, name)

    def make(*a, **k):
        sim, sfx = mk(*a, **k)
        keep["sim"], step = sim, sim.step_fixed_tick

        def f_step(*a, **k):
            out = step(*a, **k)
            for w in sim.wrestlers:
                d = str(w.state) in ("down", "floor_flat", "fall")
                c["falls"] += d and not down.get(id(w))
                down[id(w)] = d
            return out
        sim.step_fixed_tick = f_step
        return sim, sfx

    MF.after_move, play3d.make_match = f_after, make
    try:
        DB.play_match("NORMAL", seed, *DB.MATCHUPS[seed % 8], DB.SKILLS["casual"], max_seconds=420)
    finally:
        MF.after_move, play3d.make_match = after, mk
    return c, keep["sim"].clock.tick / 3600.0


def rules() -> None:
    import match_flow as MF
    import prototype as PR
    from render3d import grapple_library as GL
    from render3d.sim_bridge import STANDING_MOVES
    PR.install()
    for name in sorted(MF.NEW_MOVES):
        gid = GL.match_grapple_id(name)
        g = GL.get_grapple(gid) if gid else None
        check(g is not None and g.display_name.upper() == name and all(k.vic_standing for k in g.phases) and gid in STANDING_MOVES,
              f"{name} has its own animation and he stays up")
    big = {m for t in (PR.ARCHETYPE_GRAPPLE_TABLE,) for tbl in t.values() for row in tbl.values() for m in row} - MF.STANDING
    for who in ("hogan", "bret", "hbk", "austin", "flair"):
        a = NS(roster_id=who, ai_style="", momentum=0.0, proto_clock=50.0, control="P1", damage=0.0)
        b = NS(roster_id="diesel", ai_style="", momentum=0.0, proto_clock=50.0, control="CPU", damage=30.0, state="dizzy",
               outside_ring=False, dizzy_timer=0.0, start_state=lambda s: None)
        seq = []
        for _ in range(4):
            mv = MF.choose("X", b, a)[0]
            MF.before_move(b, mv)
            MF.after_move(a, b, mv)
            seq.append(mv)
        check(all(m in MF.STANDING for m in seq[:3]) and seq[3] not in MF.STANDING and (seq[3] in big or who in PR.LEGEND_GRAPPLE_OVERRIDES),
              f"{who}: {' > '.join(seq)}")
        it = NS(p1=a, p2=b)
        check(MF.setup_of(b) == 0.0 and MF.lockup_lead(it) == -MF.FIRED_UP_LEAD and MF.lockup_lead(it) == 0.0,
              f"{who}: the set-up is spent and the other man starts the next lock-up ahead, once")


def flow() -> None:
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(match, range(700, 712)))
    c, mins = Counter(), sum(r[1] for r in rows)
    for r in rows:
        c.update(r[0])
    check(c["falls"] / mins <= 7.8, f"{c['falls'] / mins:.1f} falls a minute (<= 7.8)")
    check(2.0 <= c["setup"] / max(1, c["big"]) <= 6.0, f"{c['setup'] / max(1, c['big']):.1f} set-up moves to a big move (2-6)")
    top = max(c["big_me"], c["big_cpu"]) / max(1, c["big"])
    check(top <= 0.85, f"big moves: player {c['big_me']}, CPU {c['big_cpu']} (neither over 85 %)")


def main() -> int:
    rules()
    flow()
    print(f"\nWRC32 GATE: {len(BAD)} FAILURE(S)" if BAD else "\nWRC32 GATE: ALL PASSED")
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
