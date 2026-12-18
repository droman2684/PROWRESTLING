"""RC3: 5-Star Classic Match Rating Engine, Star Renderer & Persistent Hall of Fame Match Ledger.

Evaluates completed matches on a classic 0.50 to 5.00 Star scale (0.25-star increments) plus
a 0-100% Fire Pro-style Match Evaluation Grade based on pacing, move variety, reversals,
near-falls, rope breaks, comeback surges, big spots, and decisive finishes.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
import os
from typing import Any

import pygame


@dataclass
class MatchRatingResult:
    """Authoritative post-match star rating, Fire Pro percentage grade, and Moment of the Match."""

    stars: float
    score_pct: int
    grade: str
    moment_of_match: str
    breakdown: dict[str, float] = field(default_factory=dict)

    @property
    def stars_text(self) -> str:
        return f"{self.stars:.2f}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def grade_for_stars(stars: float) -> str:
    if stars >= 4.75:
        return "5-STAR MASTERPIECE!"
    if stars >= 4.25:
        return "INSTANT CLASSIC"
    if stars >= 3.75:
        return "SHOWSTEALER"
    if stars >= 3.00:
        return "GREAT BOUT"
    if stars >= 2.25:
        return "SOLID MATCH"
    if stars >= 1.50:
        return "COMPETITIVE BOUT"
    return "SQUASH MATCH"


def compute_match_rating(
    telemetry,
    elapsed_s: float,
    match_mode: str = "SINGLES",
    finish_reason: str = "",
    *,
    is_title_match: bool = False,
    participants: int = 2,
) -> MatchRatingResult:
    """Compute deterministic 0.50-5.00 Star Classic Match Rating from MatchTelemetry."""
    elapsed = max(0.0, float(elapsed_s))
    strikes_landed = int(getattr(telemetry, "strikes_landed", 0) or 0)
    strikes_started = int(getattr(telemetry, "strikes_started", 0) or 0)
    grapples = int(getattr(telemetry, "grapples_started", 0) or 0)
    reversals = int(getattr(telemetry, "grapple_reversals", 0) or 0)
    kickouts = int(getattr(telemetry, "pin_kickouts", 0) or 0)
    near_falls_29 = int(getattr(telemetry, "near_falls_29", 0) or 0)
    rope_breaks = int(getattr(telemetry, "rope_breaks", 0) or 0)
    finishers = int(getattr(telemetry, "finishers_hit", 0) or 0)
    crit_finishers = int(getattr(telemetry, "critical_finishers_hit", 0) or 0)
    table_breaks = int(getattr(telemetry, "table_breaks", 0) or 0)
    top_dives = int(getattr(telemetry, "top_rope_dives", 0) or 0)
    comebacks = int(getattr(telemetry, "comeback_surges", 0) or 0)
    distinct_moves = len(getattr(telemetry, "distinct_moves", ()) or ())
    best_moment = str(getattr(telemetry, "best_moment", "") or "").strip()

    # 1. Base & Pacing (WRC16.3: calibrated to 3-act 4-6 min bouts & parity with Federation quick-sim)
    if elapsed < 25.0:
        pacing_pts = 0.15
    elif elapsed < 75.0:
        pacing_pts = 0.15 + 0.65 * ((elapsed - 25.0) / 50.0)
    elif elapsed <= 300.0:
        pacing_pts = 0.80 + 0.55 * min(1.0, (elapsed - 75.0) / 165.0)
    else:
        pacing_pts = 1.35

    # 2. Action & Move Variety (strikes, grapples, hit rate, unique moves)
    hit_rate = strikes_landed / float(max(1, strikes_started)) if strikes_started > 0 else 0.5
    offense_pts = min(0.60, strikes_landed * 0.015 + grapples * 0.032)
    variety_pts = min(0.60, distinct_moves * 0.08) + (0.15 if hit_rate >= 0.50 and strikes_landed >= 8 else 0.0)

    # 3. Drama & Back-and-Forth (near falls, 2.9 kick-outs, reversals, rope breaks, comebacks)
    drama_pts = min(
        1.65,
        kickouts * 0.25
        + near_falls_29 * 0.32
        + reversals * 0.20
        + rope_breaks * 0.22
        + comebacks * 0.35,
    )

    # 4. Big Spots & High-Impact Moments (finishers, critical finishers, tables, aerials)
    spots_pts = min(
        0.95,
        finishers * 0.28
        + crit_finishers * 0.22
        + table_breaks * 0.35
        + top_dives * 0.18,
    )

    # 5. Finish Quality & Stakes Bonus
    r = (finish_reason or getattr(telemetry, "finish_reason", "") or "").lower()
    if "dq" in r or "count" in r:
        finish_pts = -0.35
    elif "draw" in r:
        finish_pts = 0.25  # Classic broadway time-limit draw!
    elif any(k in r for k in ("pin", "sub", "ko", "ladder", "rumble", "cage", "iron", "falls", "survivor", "chamber", "wargames")):
        finish_pts = 0.40
    else:
        finish_pts = 0.20

    stakes_pts = 0.20 if is_title_match else 0.0
    if match_mode in ("STEEL CAGE", "LADDER", "ROYAL RUMBLE", "HELL IN A CELL", "ELIMINATION CHAMBER", "WARGAMES") or participants >= 4:
        stakes_pts += 0.15

    raw_stars = 1.15 + pacing_pts + offense_pts + variety_pts + drama_pts + spots_pts + finish_pts + stakes_pts
    clamped = max(0.50, min(5.00, raw_stars))
    # Snap cleanly to classic quarter-star increments (0.25★)
    stars = round(clamped * 4.0) / 4.0
    score_pct = max(15, min(100, int(round((clamped / 5.0) * 100.0))))

    if not best_moment:
        if table_breaks > 0:
            best_moment = "CRASH THROUGH THE ANNOUNCE TABLE!!"
        elif crit_finishers > 0:
            best_moment = "CRITICAL-TIER FINISHER IMPACT!!"
        elif near_falls_29 > 0:
            best_moment = "HEART-STOPPING 2.9 NEAR-FALL KICK-OUT!"
        elif comebacks > 0:
            best_moment = "ELECTRIC COMEBACK SURGE!"
        elif finishers > 0:
            best_moment = "DEVASTATING SIGNATURE FINISHER!"
        elif top_dives > 0:
            best_moment = "HIGH-FLYING TOP ROPE DIVE!"
        elif reversals >= 2:
            best_moment = "CLINICAL COUNTER-WRESTLING EXCHANGE!"
        elif "sub" in r or "tap" in r:
            best_moment = "DRAMATIC SUBMISSION TAP-OUT FINISH!"
        elif "ladder" in r:
            best_moment = "UNHOOKING CHAMPIONSHIP GOLD AT THE SUMMIT!"
        elif "cage" in r:
            best_moment = "ESCAPE OVER THE 18-FT BLUE STEEL CAGE!"
        elif "ko" in r:
            best_moment = "REFEREE STOPPAGE KNOCKOUT FINISH!"
        elif "rumble" in r:
            best_moment = "OVER-THE-TOP ROYAL RUMBLE VICTORY!"
        elif "draw" in r:
            best_moment = "BROADWAY TIME-LIMIT DRAW CLASSIC!"
        else:
            best_moment = "DECISIVE 1 - 2 - 3 PINFALL VICTORY!"

    return MatchRatingResult(
        stars=stars,
        score_pct=score_pct,
        grade=grade_for_stars(stars),
        moment_of_match=best_moment,
        breakdown={
            "pacing": round(pacing_pts, 2),
            "offense": round(offense_pts + variety_pts, 2),
            "drama": round(drama_pts, 2),
            "spots": round(spots_pts, 2),
            "finish": round(finish_pts + stakes_pts, 2),
        },
    )


def _star_polygon(cx: float, cy: float, outer_r: float, inner_r: float) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(10):
        ang = -math.pi * 0.5 + i * (math.pi / 5.0)
        rad = outer_r if (i % 2 == 0) else inner_r
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    return pts


def draw_star_rating(
    surf: pygame.Surface,
    x: int,
    y: int,
    stars: float,
    star_sz: int = 18,
    gap: int = 4,
) -> int:
    """Draw 5 crisp vector gold arcade stars (supports full, 3/4, 1/2, and 1/4 fills). Returns total width."""
    s_val = max(0.0, min(5.0, float(stars)))
    outer_r = star_sz * 0.5
    inner_r = outer_r * 0.44
    for i in range(5):
        cx = x + i * (star_sz + gap) + outer_r
        cy = y + outer_r
        pts = _star_polygon(cx, cy, outer_r, inner_r)
        fill_frac = max(0.0, min(1.0, s_val - i))
        # Empty recessed star base
        pygame.draw.polygon(surf, (44, 44, 54), pts)
        if fill_frac >= 0.99:
            pygame.draw.polygon(surf, (255, 212, 52), pts)
        elif fill_frac > 0.05:
            # Clip partial star fill cleanly on an offscreen SRCALPHA surface
            tmp = pygame.Surface((star_sz + 2, star_sz + 2), pygame.SRCALPHA)
            local_pts = [(px - (cx - outer_r - 1), py - (cy - outer_r - 1)) for px, py in pts]
            pygame.draw.polygon(tmp, (255, 212, 52, 255), local_pts)
            clip_w = max(1, int(round((star_sz + 2) * fill_frac)))
            surf.blit(tmp, (int(cx - outer_r - 1), int(cy - outer_r - 1)), area=pygame.Rect(0, 0, clip_w, star_sz + 2))
        pygame.draw.polygon(surf, (255, 236, 160) if fill_frac >= 0.5 else (86, 86, 100), pts, 1)
    return 5 * star_sz + 4 * gap


class MatchRecordsStore:
    """Persistent Hall of Fame Classic Matches & per-legend Best Match Rating ledger."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self.legend_best_stars: dict[str, float] = {}
        self.hall_of_fame: list[dict[str, Any]] = []
        self.kotr_crowns: dict[str, int] = {}
        self.ppv_best_stars: float = 0.0
        self.last_error: str = ""
        if self.path:
            self.load()

    def record_match(
        self,
        roster_ids: list[str],
        winner_name: str,
        match_mode: str,
        ring_theme: str,
        rating: MatchRatingResult,
        label: str = "",
    ) -> None:
        for wid in roster_ids:
            if wid:
                prev = float(self.legend_best_stars.get(wid, 0.0))
                if rating.stars > prev:
                    self.legend_best_stars[wid] = rating.stars
        entry = {
            "label": label or f"{winner_name} ({match_mode} @ {ring_theme})",
            "winner": winner_name,
            "mode": match_mode,
            "arena": ring_theme,
            "stars": rating.stars,
            "score_pct": rating.score_pct,
            "grade": rating.grade,
            "moment": rating.moment_of_match,
        }
        self.hall_of_fame.append(entry)
        self.hall_of_fame.sort(key=lambda e: (float(e.get("stars", 0.0)), int(e.get("score_pct", 0))), reverse=True)
        self.hall_of_fame = self.hall_of_fame[:12]
        if self.path:
            self.save()

    def record_kotr_crown(self, champion_id: str) -> None:
        if champion_id:
            self.kotr_crowns[champion_id] = int(self.kotr_crowns.get(champion_id, 0)) + 1
            if self.path:
                self.save()

    def record_ppv_rating(self, stars: float) -> None:
        if stars > self.ppv_best_stars:
            self.ppv_best_stars = round(float(stars), 2)
            if self.path:
                self.save()

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "legend_best_stars": dict(self.legend_best_stars),
            "hall_of_fame": list(self.hall_of_fame),
            "kotr_crowns": dict(self.kotr_crowns),
            "ppv_best_stars": self.ppv_best_stars,
        }

    def save(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target:
            return False
        tmp = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
            self.last_error = ""
            return True
        except OSError as exc:
            self.last_error = f"Records save failed: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                return False
            lbs = data.get("legend_best_stars", {})
            if isinstance(lbs, dict):
                self.legend_best_stars = {str(k): float(v) for k, v in lbs.items()}
            hof = data.get("hall_of_fame", [])
            if isinstance(hof, list):
                self.hall_of_fame = [e for e in hof if isinstance(e, dict)][:12]
            kc = data.get("kotr_crowns", {})
            if isinstance(kc, dict):
                self.kotr_crowns = {str(k): int(v) for k, v in kc.items()}
            self.ppv_best_stars = float(data.get("ppv_best_stars", 0.0))
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = f"Records load failed: {type(exc).__name__}"
            return False
