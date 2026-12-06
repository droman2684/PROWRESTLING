"""Empire Sports Pro Wrestling — 0–99 Wrestler Rating System & Competitive Gameplay Impact.

Provides authentic 7-attribute ratings (PWR, SPD, TEC, TOU, SUB, STM, CHA) + computed OVR (0–99)
for every wrestler on the roster, and bounded gameplay multiplier helpers wired directly into:
  - Timed reversal window width (TEC)
  - Active Pin Kick-Out Tension Bar sweet spot & needle speed (TOU)
  - Submission rope-crawl speed vs. hold pressure (PWR/TOU vs. attacker SUB)
  - Incoming damage toughness mitigation & grapple control (TOU, TEC, PWR)
  - Stamina recovery & conditioning (STM)
  - Momentum / taunt / variety gain & Fighting Spirit duration (CHA, TOU)
  - Federation auto-sim match outcomes & Power Rankings (OVR)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class WrestlerRatings:
    pwr: int   # Power: strike, slam & heavy lift impact
    spd: int   # Speed: footwork, rope run & aerial agility
    tec: int   # Technique: reversal timing window & grapple lock-up edge
    tou: int   # Toughness: pin kick-out sweet spot, damage mitigation & 2.9 resilience
    sub: int   # Submission: hold lock pressure & anti-crawl resistance
    stm: int   # Stamina: conditioning & recovery rate
    cha: int   # Charisma: taunt/variety momentum gain & Fighting Spirit duration

    @property
    def ovr(self) -> int:
        raw = (
            0.18 * self.pwr
            + 0.14 * self.spd
            + 0.18 * self.tec
            + 0.17 * self.tou
            + 0.11 * self.sub
            + 0.11 * self.stm
            + 0.11 * self.cha
        )
        return max(50, min(99, int(round(raw))))

    def as_rows(self) -> Tuple[Tuple[str, int], ...]:
        return (
            ("PWR", self.pwr),
            ("SPD", self.spd),
            ("TEC", self.tec),
            ("TOU", self.tou),
            ("SUB", self.sub),
            ("STM", self.stm),
            ("CHA", self.cha),
        )


# Hand-tuned 0–99 Legend Profiles: (PWR, SPD, TEC, TOU, SUB, STM, CHA)
_PRESETS: Dict[str, Tuple[int, int, int, int, int, int, int]] = {
    # Active 3D Flagship Legends
    "hogan":      (94, 74, 78, 97, 74, 86, 99),  # OVR 87 — Immortal Toughness & Max Charisma
    "austin":     (90, 84, 86, 95, 80, 90, 99),  # OVR 89 — Relentless Brawler & Star Power
    "rock":       (89, 88, 86, 91, 82, 91, 99),  # OVR 90 — Electrifying All-Rounder
    "flair":      (80, 82, 95, 92, 97, 96, 98),  # OVR 91 — 60-Minute Ironman & Figure-Four Master
    "hbk":        (81, 95, 94, 90, 85, 95, 97),  # OVR 91 — Showstopper Speed, Technique & Stamina
    "bret":       (84, 86, 99, 93, 98, 95, 91),  # OVR 92 — Best There Is: Max TEC & SUB
    "macho":      (86, 90, 90, 90, 82, 92, 97),  # OVR 90 — Madness Flying Elbow & Intensity
    "warrior":    (96, 90, 74, 94, 72, 82, 95),  # OVR 87 — Explosive Powerhouse Surge
    "cena":       (93, 82, 84, 97, 86, 93, 96),  # OVR 90 — Never Give Up Resilience
    "andre":      (99, 60, 76, 98, 82, 74, 92),  # OVR 84 — Unstoppable Giant Power & Toughness

    # Stored Legend Batches & Classic Roster
    "undertaker": (95, 76, 86, 98, 88, 88, 97),
    "vader":      (97, 74, 80, 95, 78, 83, 84),
    "sting":      (88, 87, 88, 92, 92, 91, 94),
    "triple_h":   (91, 81, 90, 93, 86, 90, 93),
    "lesnar":     (99, 88, 91, 95, 92, 86, 88),
    "goldberg":   (98, 86, 76, 94, 74, 78, 93),
    "mankind":    (84, 76, 82, 99, 86, 88, 93),
    "kane":       (96, 74, 78, 95, 76, 84, 88),
    "piper":      (82, 82, 87, 91, 88, 88, 97),
    "nash":       (95, 72, 78, 90, 74, 80, 92),
    "hall":       (89, 81, 87, 88, 80, 86, 94),
    "owen":       (81, 91, 95, 87, 94, 92, 86),
    "angle":      (88, 88, 99, 93, 98, 96, 92),
    "cmpunk":     (80, 87, 94, 89, 93, 94, 96),
    "booker":     (87, 88, 86, 88, 79, 89, 92),
    "ddp":        (86, 83, 86, 90, 80, 88, 92),
    "luger":      (94, 80, 78, 88, 88, 82, 86),
    "perfect":    (84, 88, 97, 88, 90, 92, 90),
    "rude":       (88, 84, 89, 88, 84, 88, 93),
    "jake":       (84, 79, 90, 88, 86, 85, 95),
    "dibiase":    (83, 82, 91, 87, 92, 89, 94),
    "bulldog":    (93, 82, 86, 90, 82, 86, 86),
    "yokozuna":   (98, 62, 74, 96, 76, 72, 84),
    "razor":      (89, 81, 87, 88, 80, 86, 94),
    "diesel":     (95, 72, 78, 90, 74, 80, 90),
    "sid":        (96, 74, 73, 91, 72, 78, 88),
    "earthquake": (97, 65, 74, 94, 74, 74, 82),
    "bossman":    (90, 82, 81, 89, 76, 84, 84),
    "goldust":    (84, 82, 86, 86, 80, 86, 91),
    "xpac":       (75, 95, 88, 82, 82, 90, 88),
    "jarrett":    (82, 84, 89, 85, 88, 88, 88),
    "honky":      (78, 80, 81, 84, 76, 83, 91),
    "bambam":     (94, 82, 82, 92, 76, 84, 84),
    "bundy":      (95, 66, 74, 93, 74, 75, 82),
    "duggan":     (90, 76, 75, 90, 72, 82, 89),
    "hawk":       (93, 82, 80, 93, 76, 85, 88),
    "animal":     (94, 80, 79, 93, 76, 85, 87),
    "ax":         (91, 76, 80, 91, 78, 84, 85),
    "smash":      (90, 78, 80, 90, 76, 84, 85),
    "brutus":     (83, 82, 80, 85, 82, 84, 88),
    "jannetty":   (78, 93, 87, 82, 80, 89, 84),
    "mountie":    (82, 81, 84, 84, 80, 84, 85),
    "tito":       (83, 86, 88, 87, 84, 90, 86),
    "danroman":   (88, 89, 92, 91, 89, 92, 93),
    "anvil":      (92, 78, 82, 92, 76, 85, 86),
    "irs":        (84, 80, 89, 86, 84, 88, 88),
}

_CACHE: Dict[str, WrestlerRatings] = {}


def _clamp(v: float, lo: int = 55, hi: int = 99) -> int:
    return max(lo, min(hi, int(round(v))))


def _derive_from_meta(meta: dict) -> WrestlerRatings:
    """Deterministic 0–99 fallback derived from roster metadata for un-preset/custom wrestlers."""
    pwr_m = float(meta.get("power", 1.0))
    spd_m = float(meta.get("speed", 1.0))
    style = str(meta.get("ai_style", "allrounder")).lower()
    fin_t = str(meta.get("finisher_type", "impact")).lower()
    h_cm = float(meta.get("height", 188))

    pwr = _clamp(80 + (pwr_m - 1.0) * 110 + (4 if h_cm >= 195 else 0))
    spd = _clamp(80 + (spd_m - 1.0) * 120 - (6 if h_cm >= 200 else 0))
    tec = _clamp(88 if style in ("technical", "dirty_tech") else (83 if style == "allrounder" else 78))
    tou = _clamp(84 + (pwr_m - 1.0) * 55 + (5 if h_cm >= 196 else 0))
    sub = _clamp(90 if fin_t == "submission" else (84 if style in ("technical", "dirty_tech") else 76))
    stm = _clamp(85 + (spd_m - 1.0) * 60 - (5 if h_cm >= 200 else 0))
    cha = _clamp(85 + (4 if style in ("highflyer", "dirty_tech") else 0))
    return WrestlerRatings(pwr=pwr, spd=spd, tec=tec, tou=tou, sub=sub, stm=stm, cha=cha)


def get_ratings(roster_id: str, meta: Optional[dict] = None) -> WrestlerRatings:
    """Return 0–99 WrestlerRatings for a wrestler ID (using preset or deterministic derivation)."""
    key = str(roster_id or "").strip().lower()
    if key in _CACHE:
        return _CACHE[key]
    if key in _PRESETS:
        r = WrestlerRatings(*_PRESETS[key])
        _CACHE[key] = r
        return r
    if meta is None:
        try:
            from roster import ROSTER_BY_ID
            meta = ROSTER_BY_ID.get(key)
        except Exception:
            meta = None
    r = _derive_from_meta(meta or {})
    if key:
        _CACHE[key] = r
    return r


def ratings_of(w) -> WrestlerRatings:
    """Fetch cached WrestlerRatings directly from a live Wrestler object."""
    r = getattr(w, "ratings", None)
    if isinstance(r, WrestlerRatings):
        return r
    r = get_ratings(getattr(w, "roster_id", ""))
    try:
        w.ratings = r
    except Exception:
        pass
    return r


# ---------------------------------------------------------------------------
# Competitive Gameplay Impact Multipliers (Bounded & Balanced)
# ---------------------------------------------------------------------------
def _norm(val: int, mid: float = 82.0, span: float = 20.0) -> float:
    """Normalize a 0–99 rating around `mid` into roughly [-1.0, +1.0]."""
    return max(-1.2, min(1.2, (float(val) - mid) / span))


def reversal_window_s(defender) -> float:
    """Phase 1: Skill reversal window scales with TEC (115 ms at low TEC -> 175 ms at 99 TEC)."""
    tec = ratings_of(defender).tec
    return max(0.115, min(0.175, 0.142 + _norm(tec, 82.0, 22.0) * 0.036))


def pin_sweet_spot_bonus(victim) -> float:
    """Phase 2: TOU widens (+) or narrows (-) the gold kick-out sweet spot half-width."""
    tou = ratings_of(victim).tou
    return max(-0.030, min(0.055, _norm(tou, 84.0, 20.0) * 0.048))


def pin_needle_speed_mult(victim) -> float:
    """Phase 2: Higher TOU slightly steadies the pin tension needle (0.86x .. 1.10x)."""
    tou = ratings_of(victim).tou
    return max(0.86, min(1.10, 1.0 - _norm(tou, 84.0, 20.0) * 0.12))


def submission_crawl_mult(victim, attacker) -> float:
    """Phase 2: Victim's PWR/TOU accelerates rope-crawl; attacker's SUB drags it down."""
    vr = ratings_of(victim)
    ar = ratings_of(attacker)
    vic_escape = 0.55 * vr.tou + 0.45 * vr.pwr
    diff = (vic_escape - float(ar.sub)) / 40.0
    return max(0.65, min(1.35, 1.0 + diff * 0.35))


def toughness_dmg_mult(defender) -> float:
    """Incoming damage mitigation from TOU (0.90x for iron-jaw 99 TOU .. 1.07x for fragile)."""
    tou = ratings_of(defender).tou
    return max(0.90, min(1.07, 1.0 - _norm(tou, 85.0, 20.0) * 0.095))


def grapple_advantage_mult(attacker) -> float:
    """Grapple lock-up & throw effectiveness from TEC + PWR (0.90x .. 1.14x)."""
    ar = ratings_of(attacker)
    blend = 0.60 * ar.tec + 0.40 * ar.pwr
    return max(0.90, min(1.14, 1.0 + _norm(int(round(blend)), 83.0, 20.0) * 0.12))


def stamina_regen_mult(w) -> float:
    """Stamina recovery & conditioning multiplier from STM (0.84x .. 1.22x)."""
    stm = ratings_of(w).stm
    return max(0.84, min(1.22, 1.0 + _norm(stm, 84.0, 20.0) * 0.19))


def momentum_charisma_mult(w) -> float:
    """Momentum & crowd-pop gain multiplier from CHA (0.88x .. 1.24x)."""
    cha = ratings_of(w).cha
    return max(0.88, min(1.24, 1.0 + _norm(cha, 86.0, 18.0) * 0.20))


def fighting_spirit_dur(w) -> float:
    """Phase 3: Fighting Spirit comeback surge duration from CHA + TOU (3.2s .. 5.2s)."""
    r = ratings_of(w)
    blend = 0.55 * r.tou + 0.45 * r.cha
    return max(3.2, min(5.2, 4.0 + _norm(int(round(blend)), 86.0, 18.0) * 1.15))


def fed_sim_rating(roster_id: str) -> float:
    """Federation auto-sim base strength derived from OVR (matches legacy ~1.6..2.2 scale)."""
    ovr = get_ratings(roster_id).ovr
    return (ovr / 100.0) * 2.25


# ---------------------------------------------------------------------------
# RC1.5 Wrestler Identity & Archetype Feel Profile (Single Source of Truth)
# ---------------------------------------------------------------------------
def is_super_heavy(w) -> bool:
    """True for true Giants / Super-Heavyweights (Vader, Bundy, Undertaker, Bam Bam, etc.)."""
    wc = str(getattr(w, "weight_class", "") or "").lower()
    if wc == "super_heavy":
        return True
    r = ratings_of(w)
    return r.pwr >= 95 and r.spd <= 76


def sim3d_speed_mult(w) -> float:
    """Authentic per-wrestler movement speed multiplier in SIM3D:
    ~0.76x for 450 lb Giants (Bundy/Andre/Vader) up to ~1.22x for Showstoppers (HBK/Jannetty/Owen).
    Hogan (~0.93x) and Bret (~1.06x) straddle 1.0x cleanly to preserve Classic feel pacing."""
    r = ratings_of(w)
    wc = str(getattr(w, "weight_class", "heavy") or "heavy").lower()
    wc_off = {
        "cruiser": 0.07,
        "cruiserweight": 0.07,
        "light": 0.05,
        "medium": 0.02,
        "heavy": 0.0,
        "heavyweight": 0.0,
        "super_heavy": -0.09,
    }.get(wc, 0.0)
    spd_off = (float(r.spd) - 82.0) / 105.0
    return max(0.74, min(1.24, 1.0 + spd_off + wc_off))


def strike_tempo_mult(w) -> float:
    """Strike duration scale: <1.0 = snappy fast hands/feet (HBK/Owen/Bret),
    >1.0 = heavy telegraphed wind-up (Vader/Bundy/Hogan)."""
    r = ratings_of(w)
    wc = str(getattr(w, "weight_class", "heavy") or "heavy").lower()
    wc_off = {
        "cruiser": -0.06,
        "cruiserweight": -0.06,
        "light": -0.04,
        "super_heavy": 0.09,
    }.get(wc, 0.0)
    spd_off = -(float(r.spd) - 82.0) / 170.0
    return max(0.84, min(1.20, 1.0 + spd_off + wc_off))


def strike_impact_mult(w) -> float:
    """Per-wrestler strike impact weight (0.90x light cruisers .. 1.24x super-heavy monsters)."""
    r = ratings_of(w)
    wc = str(getattr(w, "weight_class", "heavy") or "heavy").lower()
    wc_off = {
        "cruiser": -0.04,
        "cruiserweight": -0.04,
        "super_heavy": 0.08,
    }.get(wc, 0.0)
    pwr_off = (float(r.pwr) - 86.0) / 110.0
    return max(0.88, min(1.26, 1.0 + pwr_off + wc_off))


def giant_poise_active(defender, attacker, is_kick: bool = False, heavy: bool = False) -> bool:
    """Fresh Super-Heavyweights shrug off light Step-0 non-kick strikes from smaller foes
    without staggering, forcing combos, kicks, running charges, or heavy blows to rock them."""
    if is_kick or heavy:
        return False
    if not is_super_heavy(defender):
        return False
    if float(getattr(defender, "damage", 0.0)) >= 35.0:
        return False
    if str(getattr(defender, "state", "")) not in ("idle", "walk", "taunt"):
        return False
    if is_super_heavy(attacker):
        return False
    step = int(getattr(attacker, "combo_step", 0))
    if step >= 1 or bool(getattr(attacker, "attack_momentum", False)):
        return False
    return True


def climb_speed_mult(w) -> float:
    """Turnbuckle climb cadence: Showstoppers/Cruisers scale up fast (1.35x); Giants are deliberate (0.72x)."""
    r = ratings_of(w)
    wc = str(getattr(w, "weight_class", "heavy") or "heavy").lower()
    if wc in ("cruiser", "cruiserweight", "light") or r.spd >= 90:
        return 1.32
    if wc == "super_heavy" or r.spd <= 72:
        return 0.74
    return 1.0


def aerial_power_mult(w) -> float:
    """Diving attack bonus for agile Showstoppers / High-Flyers (HBK, Macho, Jannetty, Owen)."""
    from movesets import wrestler_archetype
    arch = wrestler_archetype(str(getattr(w, "roster_id", "")), str(getattr(w, "ai_style", "")))
    if arch == "showstopper":
        return 1.20
    if arch == "technician":
        return 1.08
    return 1.0
