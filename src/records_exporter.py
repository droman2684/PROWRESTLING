"""RC6: Match Telemetry, CSV Hall of Fame & Full Championship Dossier Exporter.

Provides clean, atomic exports of live match telemetry, per-legend Best Match Ratings,
Hall of Fame classics, Career records, King of the Ring results, and Book-Your-Own-PPV
Show cards into an `exports/` directory.
"""

from __future__ import annotations

import csv
import json
import os
from typing import Any

from roster import ROSTER_BY_ID


def _atomic_write_text(path: str, content: str) -> str:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return path


def export_match_telemetry_json(sim, out_dir: str, filename: str = "last_match_telemetry.json") -> str:
    """Export the most recent match's complete telemetry, custom rules, commentary & 5-Star rating to JSON."""
    rating = getattr(sim, "last_match_rating", None)
    winner = getattr(sim.match, "winner", None)
    payload: dict[str, Any] = {
        "match_mode": getattr(sim, "match_mode", "SINGLES"),
        "ring_theme": getattr(sim, "ring_theme", "CLASSIC WWF"),
        "elapsed_s": round(float(getattr(sim, "match_elapsed", 0.0)), 2),
        "winner": winner.name if winner is not None else "DRAW",
        "participants": [
            {
                "id": w.roster_id,
                "name": w.name,
                "damage": round(float(w.damage), 1),
                "momentum": round(float(w.momentum), 1),
                "trait": getattr(w, "trait", ""),
            }
            for w in getattr(sim, "wrestlers", [])
        ],
        "rules": sim.rules.to_dict() if hasattr(sim, "rules") else {},
        "telemetry": sim.telemetry.summary() if hasattr(sim, "telemetry") else {},
        "rating": rating.to_dict() if rating is not None else None,
        "commentary_log": list(getattr(sim.commentary, "history", [])) if hasattr(sim, "commentary") else [],
    }
    out_path = os.path.join(out_dir, filename)
    return _atomic_write_text(out_path, json.dumps(payload, indent=2))


def export_records_csv(records_store, out_dir: str, filename: str = "hall_of_fame_records.csv") -> str:
    """Export Hall of Fame classic matches & star ratings to a clean CSV spreadsheet."""
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, filename)
    tmp = f"{out_path}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Rank", "Label", "Winner", "Mode", "Arena", "Stars", "ScorePct", "Grade", "MomentOfTheMatch"])
        for idx, entry in enumerate(getattr(records_store, "hall_of_fame", []), start=1):
            writer.writerow([
                idx,
                entry.get("label", ""),
                entry.get("winner", ""),
                entry.get("mode", ""),
                entry.get("arena", ""),
                f"{float(entry.get('stars', 0.0)):.2f}",
                int(entry.get("score_pct", 0)),
                entry.get("grade", ""),
                entry.get("moment", ""),
            ])
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, out_path)
    return out_path


def export_full_dossier_markdown(
    records_store,
    career_state=None,
    tournament_state=None,
    ppv_state=None,
    out_dir: str = "exports",
    filename: str = "wrestling_records_dossier.md",
) -> str:
    """Export a readable Markdown Championship, Career, KOTR & PPV Records Dossier."""
    lines: list[str] = [
        "# Front Page Sports: Pro Wrestling — Championship & Match Records Dossier",
        "",
    ]

    if career_state is not None and getattr(career_state, "active", False):
        pe = career_state.player_entry
        ic_s = "CHAMPION" if career_state.ladders["IC"]["champion"] else f"Rung {career_state.ladders['IC']['rung'] + 1}/6"
        w_s = "CHAMPION" if career_state.ladders["WORLD"]["champion"] else f"Rung {career_state.ladders['WORLD']['rung'] + 1}/6"
        t_s = "CHAMPION" if career_state.ladders.get("TAG", {}).get("champion") else f"Rung {career_state.ladders.get('TAG', {}).get('rung', 0) + 1}/6"
        lines.extend([
            "## Championship Career Profile",
            f"- **Superstar:** {pe['name']} ({pe['nickname']})",
            f"- **Record:** {career_state.wins}W - {career_state.losses}L (Best Streak: {career_state.best_streak})",
            f"- **Titles:** IC: {ic_s} | World: {w_s} | Tag Team: {t_s}",
            f"- **Best Career Bout:** {career_state.best_match_stars:.2f} ★ {career_state.best_match_label}",
            "",
        ])

    if tournament_state is not None and getattr(tournament_state, "active", False):
        champ_n = ROSTER_BY_ID.get(tournament_state.champion_id, {}).get("name", "In Progress")
        lines.extend([
            "## King of the Ring Tournament",
            f"- **Bracket:** {tournament_state.size}-Legend Single Elimination @ {tournament_state.ring_theme}",
            f"- **Champion:** {champ_n}",
            "",
        ])

    if ppv_state is not None and getattr(ppv_state, "matches", None):
        lines.extend([
            f"## Book-Your-Own-PPV Show: {ppv_state.brand_name}",
            f"- **Completed:** {ppv_state.completed_count}/{len(ppv_state.matches)} | **Show Rating:** {ppv_state.show_rating_stars():.2f} ★",
            "",
        ])

    hof = getattr(records_store, "hall_of_fame", []) if records_store is not None else []
    lines.append("## Hall of Fame Classic Matches")
    if not hof:
        lines.append("- No recorded matches yet.")
    else:
        for i, e in enumerate(hof, start=1):
            lines.append(
                f"{i}. **{e.get('winner', '')}** — {e.get('mode', '')} @ {e.get('arena', '')} — "
                f"**{float(e.get('stars', 0.0)):.2f} ★ ({e.get('grade', '')})** — *{e.get('moment', '')}*"
            )
    lines.append("")
    return _atomic_write_text(os.path.join(out_dir, filename), "\n".join(lines))
