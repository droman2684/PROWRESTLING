"""WRC7.4 gate: CPU matches build to the finisher (pacing).

Ten seeded CPU-vs-CPU singles over five pairings:

  build          the first finisher lands after 40 % of the match on average, and never in the
                 first 30 seconds
  escalation     the average move tier (weak 1 .. finisher 4) of the last third beats the first
                 third, in the average and in at least 6 of the 10 matches
  no spam        the finisher button is pressed <= 6 times a match on average (a press that
                 misses waits 2.5 s; the finisher waits for 40+ damage)
  finishes       >= 7 of the 10 matches see a finisher land
"""
import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
sys.path[:0] = [ROOT + "/src", ROOT + "/tools"]
import match_harness as MH
MH.setup()
import play3d, main
from combat_tactics import ensure_tactics
from render3d import grapple_library as GL
TIER = {"weak": 1, "medium": 2, "strong": 3, "finisher": 4}
PAIRS = (("hogan", "bret"), ("austin", "rock"), ("flair", "hbk"), ("macho", "warrior"), ("vader", "undertaker"))
T = [0]
fin_btn = []
od = main.decide_ai
def dai(ai, *a, **k):
    d = od(ai, *a, **k)
    if d.btn == "FIN":
        fin_btn.append((T[0] / 60.0, ai.roster_id, float(ai.target.damage) if ai.target is not None else -1))
    return d
main.decide_ai = dai
R = []
for seed in range(10):
    a, b = PAIRS[seed % len(PAIRS)]
    sim, sfx = play3d.make_match(a, b, 400 + seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers: w.control = "CPU"
    tac = ensure_tactics(sim)
    tel = sim.match.telemetry
    ev = []
    orm = tel.record_move
    def rm(name, _orm=orm):
        ev.append((T[0] / 60.0, str(name)))
        return _orm(name)
    tel.record_move = rm
    fin_btn.clear(); fins = []; last_f = 0
    T[0] = 0
    while T[0] < 60 * 60 * 8 and not sim.match.is_victory:
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx); sim.clock.tick += 1
        tac.step(sim, 1 / 60, (0, 0), False, sfx); T[0] += 1
        if tel.finishers_hit > last_f:
            fins.append(round(T[0] / 60.0)); last_f = tel.finishers_hit
    L = T[0] / 60.0
    def tier(n):
        gid = GL.match_grapple_id(n)
        return TIER.get(GL.get_grapple(gid).tier, 2) if gid else 1.5
    thirds = [[tier(n) for (tt, n) in ev if k * L / 3 <= tt < (k + 1) * L / 3] for k in range(3)]
    tiers = [sum(x) / max(1, len(x)) for x in thirds]
    R.append(dict(L=L, fins=fins, presses=len(fin_btn), t1=tiers[0], t3=tiers[2]))
    print(f"    {seed} {a} v {b}: {L:.0f}s, finisher presses {len(fin_btn)}, finishers at {fins}, tier by third "
          f"{[round(x, 2) for x in tiers]}")

FAILS = []
def check(cond, msg):
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)
withf = [r for r in R if r["fins"]]
frac = sum(r["fins"][0] / r["L"] for r in withf) / max(1, len(withf))
check(frac >= 0.40 and all(r["fins"][0] >= 30 for r in withf),
      f"first finisher at {frac * 100:.0f} % of the match on average (>= 40 %), none before 30 s")
t1 = sum(r["t1"] for r in R) / len(R); t3 = sum(r["t3"] for r in R) / len(R)
up = sum(r["t3"] > r["t1"] for r in R)
check(t3 > t1 and up >= 6, f"move tier {t1:.2f} -> {t3:.2f} first to last third, rising in {up}/10 (>= 6)")
pr = sum(r["presses"] for r in R) / len(R)
check(pr <= 6.0, f"finisher presses {pr:.1f} a match (<= 6)")
check(len(withf) >= 7, f"{len(withf)}/10 matches see a finisher land (>= 7)")
print(f"\nWRC7.4 PACING GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
sys.exit(1 if FAILS else 0)
