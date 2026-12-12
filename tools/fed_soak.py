"""WRC12.6 Federation soak: book (rules booker), sim and advance N years; check the economy and ratings.

    python tools/fed_soak.py --years 10 [--json out.json]

Checks, every show: rated (TV rating 1-9.9), nobody twice on a card, only contracted wrestlers booked,
champions under contract, roster within its floor and the pool. Over the run: the budget is never
stuck at zero for a whole year, never runs away (no year gains more than MAX_YEAR_GAIN), every year
gets its awards, and the save round-trips at the end.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

SHOWS_PER_YEAR = 60
MAX_YEAR_GAIN = 600_000


def soak(years: int = 10) -> dict:
    import federation3d as FED
    import fed_depth
    st = FED.new_federation()
    problems: list[str] = []
    yearly = []
    zero_run = worst_zero = 0
    pool = set(FED._available_3d_roster())
    for y in range(years):
        b0 = st.budget
        for _ in range(SHOWS_PER_YEAR):
            workers = [x for m in st.card for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x and m.mode != "rumble"]
            if len(workers) != len(set(workers)):
                problems.append(f"{st.short_date()}: a wrestler is booked twice: {sorted(workers)}")
            off = [w for w in workers if w not in st.contracts]
            if off:
                problems.append(f"{st.short_date()}: booked without a contract: {off}")
            st.sim_all_remaining()
            st.advance_calendar()
            rec = st.ratings_history[-1]
            if not (1.0 <= rec["tv"] <= 9.9):
                problems.append(f"{rec['date']}: TV rating {rec['tv']}")
            zero_run = zero_run + 1 if st.budget == 0 else 0
            worst_zero = max(worst_zero, zero_run)
            for t in ("world", "ic"):
                h = st.title_holder(t)
                if h and h not in st.contracts:
                    problems.append(f"{st.short_date()}: {t} champion {h} is not under contract")
            if not (fed_depth.ROSTER_MIN <= len(st.contracts) <= len(pool)):
                problems.append(f"{st.short_date()}: roster size {len(st.contracts)}")
        rows = st.ratings_history[-SHOWS_PER_YEAR:]
        gain = st.budget - b0
        if gain > MAX_YEAR_GAIN:
            problems.append(f"year {y + 1}: budget ran away (+${gain:,})")
        yearly.append({"year": y + 1, "budget": st.budget, "gain": gain, "signed": len(st.contracts),
                       "free_agents": len(st.free_agents), "tv": round(statistics.mean(r["tv"] for r in rows), 2),
                       "stars": round(statistics.mean(r["stars"] for r in rows), 2),
                       "won_nights": sum(1 for r in rows if r["tv"] >= r["rival"]),
                       "morale": round(statistics.mean(st.morale.get(l, 75) for l in st.contracts))})
    if worst_zero >= SHOWS_PER_YEAR:
        problems.append(f"broke for {worst_zero} shows in a row")
    if len(st.year_awards) < years:
        problems.append(f"only {len(st.year_awards)} year awards for {years} years")
    again = FED.FederationState.from_dict(json.loads(json.dumps(st.to_dict())))
    if again.to_dict() != json.loads(json.dumps(st.to_dict())):
        problems.append("the save does not round-trip")
    reigns = {t: len(fed_depth.reigns(st, t)) for t in ("world", "ic", "tag")}
    return {"years": yearly, "problems": problems, "reigns": reigns, "shows": len(st.ratings_history),
            "final_budget": st.budget}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=10)
    ap.add_argument("--json")
    a = ap.parse_args()
    rep = soak(a.years)
    for y in rep["years"]:
        print(f"Y{y['year']:>2}: budget ${y['budget']:>9,} ({y['gain']:+,})  roster {y['signed']} (+{y['free_agents']} FA)  "
              f"TV {y['tv']:.2f}  stars {y['stars']:.2f}  won {y['won_nights']}/{SHOWS_PER_YEAR}  morale {y['morale']}")
    print("reigns:", rep["reigns"])
    for p in rep["problems"]:
        print("PROBLEM:", p)
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return 1 if rep["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
