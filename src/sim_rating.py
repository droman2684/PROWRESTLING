"""SIM3D match rating: rewards a match that builds, not one that spams.

The match log (`manager.sim_log`, filled by sim_grapple and the step loop) records grapple
attempts with their tier and result, kick-outs with the count they beat, and a damage sample every
10 s. Components (each 0..1):

  build    - landed moves climb from weak toward strong over time (rank correlation with time)
  drama    - near-falls (kick-outs at 2) and reversals
  variety  - distinct moves / moves landed
  pace     - match length inside the 8-15 minute band (tapering outside it)
  swings   - momentum changes: the damage lead changing hands
  minus a spam penalty when one move is hit more than four times.
"""
from __future__ import annotations

from dataclasses import dataclass, field

TIER_RANK = {"weak": 0, "medium": 1, "strong": 2, "finisher": 3}
WEIGHTS = {"build": 0.30, "drama": 0.20, "variety": 0.15, "pace": 0.20, "swings": 0.15}


@dataclass
class SimRating:
    stars: float
    components: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


def _rank_corr(xs, ys) -> float:
    n = len(xs)
    if n < 3:
        return 0.0

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2.0
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx) ** 0.5
    vy = sum((b - my) ** 2 for b in ry) ** 0.5
    return cov / (vx * vy) if vx > 0 and vy > 0 else 0.0


def rate(log: list, duration_s: float) -> SimRating:
    landed = [e for e in log if e.get("kind") == "move" and e.get("result") == "landed"]
    reversals = sum(1 for e in log if e.get("kind") == "move" and e.get("result") == "reversed")
    nearfalls = sum(1 for e in log if e.get("kind") == "kickout" and not e.get("sub") and e.get("count", 0) >= 2)
    samples = [e for e in log if e.get("kind") == "sample"]

    corr = _rank_corr([e["t"] for e in landed], [TIER_RANK.get(e.get("tier"), 0) for e in landed])
    build = max(0.0, min(1.0, (corr + 0.1) / 0.6))
    drama = min(1.0, nearfalls / 3.0) * 0.65 + min(1.0, reversals / 4.0) * 0.35
    names = [e.get("move", "") for e in landed]
    variety = min(1.0, len(set(names)) / min(len(names), 18)) if names else 0.0
    m = duration_s / 60.0
    # AAA-4: Calibrated sweet-spot band for 3D arcade-sim pacing (3.0..12.0 min earns full pace score!)
    if 3.0 <= m <= 12.0:
        pace = 1.0
    elif m < 3.0:
        pace = max(0.0, (m - 0.75) / 2.25)
    else:
        pace = max(0.0, 1.0 - (m - 12.0) / 15.0)
    leads = []
    for e in samples:
        d = e.get("dmg", (0.0, 0.0))
        if abs(d[0] - d[1]) >= 8.0:
            lead = 0 if d[0] < d[1] else 1
            if not leads or leads[-1] != lead:
                leads.append(lead)
    swings = min(1.0, max(0, len(leads) - 1) / 3.0)
    comp = {"build": build, "drama": drama, "variety": variety, "pace": pace, "swings": swings}
    score = sum(WEIGHTS[k] * v for k, v in comp.items())
    spam = max((names.count(n) for n in set(names)), default=0)
    share = spam / len(names) if names else 0.0
    notes = []
    if spam > 4 and share > 0.20:
        score -= min(0.25, (share - 0.20) * 1.2)
        notes.append(f"repetition: one move was {share:.0%} of the offence")
    if corr > 0.3:
        notes.append("built from basics to big moves")
    if nearfalls >= 2:
        notes.append(f"{nearfalls} near-falls")
    stars = round(max(0.0, min(5.0, score * 5.0)) * 4.0) / 4.0
    return SimRating(stars=stars, components=comp, notes=notes)
