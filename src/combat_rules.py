"""Phase 3: Centralized, Testable Core Wrestling Rules & Match Telemetry Instrumentation.

Provides a single explicit source of truth (no hidden stacked bonuses!) for:
  - Genesis-calibrated locomotion speeds, X:Y depth ratio, and crisp boot-stop traction
  - Strike durations, whiff recovery penalties, and differentiated Light vs. Heavy hit-stun
  - Anti-infinite-stun (3-hit knockdown cap + max 2 ground-stomp extensions)
  - Explicit Health / Stamina / Underdog Comeback / Down-Duration / Pin-Cadence formulas
  - Lightweight MatchTelemetry for Phase 0 vs. Phase 3 instrumented comparisons
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math

# =============================================================================
#  1. LOCOMOTION & BOOT-TRACTION CONSTANTS (WRESTLEFEST-CALIBRATED ARCADE PACE)
# =============================================================================

WALK_SPEED_X: float = 312.0       # ~35.2% Ring-W/s Hogan, ~40.7% Perfect (WrestleFest 39-43% zone)
WALK_SPEED_Y: float = 208.0       # 1.50:1 fluid 3D brawler ratio (vs old 1.85:1 Genesis lane lock)
WALK_ACCEL_RATE: float = 28.0     # Snappy step initiation
WALK_STOP_DAMP: float = 0.36      # Crisp 2-3 frame boot stop
WALK_STOP_SNAP_VEL: float = 24.0  # Velocity threshold to snap cleanly to idle
ROPE_RUN_SPEED: float = 565.0     # ~64.3% Ring-W/s (WrestleFest measured 67.8%)
ROPE_REBOUND_SPEED: float = 600.0

# =============================================================================
#  2. STRIKE TIMING, WHIFF RECOVERY & DIFFERENTIATED LIGHT VS. HEAVY HIT-STUN
# =============================================================================

PUNCH_DUR_BY_STEP: tuple[float, float, float] = (0.25, 0.28, 0.34)  # Jab / Cross / Haymaker
PUNCH_RUNNING_DUR: float = 0.36   # RR 0x086 Running Leaping Clothesline
KICK_STAND_DUR: float = 0.38      # RR 0x082 Standing Kick
KICK_RUNNING_DUR: float = 0.50    # RR 0x092 Flying Dropkick (leap -> flat land -> roll-up)
STOMP_DUR: float = 0.32           # RR 0x08C Ground Stomp (6f x 5)
ELBOW_DROP_DUR: float = 0.72      # RR 0x088 Leaping Elbow Drop (7f x 11, oy=-46)
KNEE_DROP_DUR: float = 0.56       # RR 0x08E Leaping Knee Drop (7f x 11, oy=-16)
DOWN_ROLL_DUR: float = 0.36       # RR 0x050/0x052 Downed Roll Dodge (6f x 4)

# Punishable whiff recovery penalty added ONLY when an attack misses completely!
WHIFF_PENALTY_PUNCH: float = 0.08       # +5 frames recovery on standing punch whiff
WHIFF_PENALTY_KICK: float = 0.10        # +6 frames recovery on standing kick whiff
WHIFF_PENALTY_STOMP: float = 0.10       # +6 frames recovery on stomp whiff
WHIFF_PENALTY_GROUND_DROP: float = 0.12 # +7 frames recovery on missed elbow/knee drop

# Differentiated Hit-Stun (referencing Genesis ~19f light vs ~31f heavy ratio!)
HIT_STUN_LIGHT: float = 0.28        # 17 frames (Jab / Cross)
HIT_STUN_HEAVY: float = 0.42        # 25 frames (Big Boot / Heavy / Rebound non-KD — 1.5x light!)
HIT_STUN_RECOIL: float = 0.30       # 18 frames (Parry / Kickout / Reversal stagger)

# Anti-Infinite-Stun & Ground-Stomp Caps
MAX_STANDING_HIT_CHAIN: int = 3     # 3rd chained hit ALWAYS knocks down + grants wake-up guard
MAX_STOMP_EXTENSIONS: int = 2       # 3rd consecutive ground stomp forces immediate protected getup!
WAKEUP_MASH_REDUCTION: float = 0.12 # Downed human mash trims 0.12s/tap (capped at 35% of down_duration)
WAKEUP_MASH_MAX_FRAC: float = 0.35

# =============================================================================
#  3. PIN CADENCE & GRAPPLE CONTEST CONSTANTS
# =============================================================================

# Phase 0 Target: ~3.8-4.4s 3-count (Genesis measured 4.88s; old prototype 3.55s)
PIN_COUNT_1_TIME: float = 1.20
PIN_COUNT_2_TIME: float = 2.55
PIN_COUNT_3_TIME: float = 4.05
PIN_SPIRIT_TIME: float = 3.82       # Dramatic 2.9 Fighting Spirit kickout right before 3!
PIN_ROPE_BREAK_TIME: float = 1.15
PIN_REF_MAX_DELAY: float = 0.45     # Cap ref arrival delay so ref never softlocks a pin

# Fair Grapple Contest Constants
MASH_MIN_TAP_INTERVAL: float = 0.08   # 12.5 Hz human tap cap (prevents macro exploits)
GRAPPLE_STALEMATE_MARGIN: float = 0.08
TIMING_CONTEST_DURATION: float = 1.45
TIMING_SYNC_GRACE: float = 0.18       # Short reaction window so 2nd player can answer same-beat lock-in
TIMING_TIE_TOLERANCE: float = 0.025   # Equal accuracy -> clean Stalemate Break!
TIMING_CURSOR_SPEED: float = 1.35


# =============================================================================
#  4. PURE, TESTABLE RULES FUNCTIONS (HEALTH / STAMINA / COMEBACK / RECOVERY)
# =============================================================================

def strike_total_duration(state: str, combo_step: int, attack_momentum: bool, landed: bool) -> float:
    """Authoritative total duration for a strike, including punishable whiff recovery."""
    if state == "punch":
        base = PUNCH_RUNNING_DUR if attack_momentum else PUNCH_DUR_BY_STEP[min(2, max(0, combo_step))]
        return base if (landed or attack_momentum) else (base + WHIFF_PENALTY_PUNCH)
    if state == "kick":
        base = KICK_RUNNING_DUR if attack_momentum else KICK_STAND_DUR
        return base if (landed or attack_momentum) else (base + WHIFF_PENALTY_KICK)
    if state == "stomp":
        return STOMP_DUR if landed else (STOMP_DUR + WHIFF_PENALTY_STOMP)
    if state == "elbow_drop":
        return ELBOW_DROP_DUR if landed else (ELBOW_DROP_DUR + WHIFF_PENALTY_GROUND_DROP)
    if state == "knee_drop":
        return KNEE_DROP_DUR if landed else (KNEE_DROP_DUR + WHIFF_PENALTY_GROUND_DROP)
    return 0.30


def stamina_fatigue_mult(stamina: float) -> float:
    """Explicit fatigue rule: below 20% stamina slows walk & grapple push by 14%."""
    return 0.86 if stamina < 20.0 else 1.0


def comeback_momentum_mult(actor_damage: float, opp_damage: float) -> float:
    """Explicit underdog comeback rule: +20% momentum gain when trailing heavily (>=65% dmg & +20% behind)."""
    if actor_damage >= 65.0 and actor_damage >= opp_damage + 20.0:
        return 1.20
    return 1.0


def compute_down_duration_rule(damage: float, finisher_stun_active: bool) -> float:
    """Explicit damage-scaled knockdown recovery duration (seconds)."""
    d = max(0.0, min(100.0, float(damage)))
    if d < 35.0:
        dur = 0.78 + (d / 100.0) * 0.55
    elif d < 75.0:
        dur = 1.30 + (d / 100.0) * 1.15
    else:
        dur = 1.95 + (d / 100.0) * 1.50
    if finisher_stun_active:
        dur += 1.15
    return dur


def compute_escape_window(
    damage: float,
    finisher_stun_active: bool,
    *,
    limb_wear: float = 0.0,
    dirty_pin: bool = False,
) -> tuple[float, float]:
    """Return (green_zone_width, needle_speed) for timed pin/submission escape.

    Sprint 2: Matching limb wear (>=40%) and Heel Dirty Pins (Feet on Ropes / Pulling Tights)
    tighten the escape window and quicken the needle while preserving base calibration at 0.
    """
    dmg_f = max(0.0, min(1.0, damage / 100.0))
    zone_w = max(0.11, 0.38 - dmg_f * 0.24)
    speed = 1.00 + dmg_f * 0.90
    if finisher_stun_active:
        zone_w = max(0.075, zone_w * 0.60)
        speed *= 1.24
    if limb_wear >= 40.0:
        lw_t = max(0.0, min(1.0, (limb_wear - 40.0) / 60.0))
        zone_w = max(0.068, zone_w * (1.0 - 0.26 * lw_t))
        speed *= (1.0 + 0.14 * lw_t)
    if dirty_pin:
        zone_w = max(0.068, zone_w * 0.76)
        speed *= 1.12
    return zone_w, speed


def hit_stun_duration_for(heavy: bool, is_kick: bool, attack_momentum: bool) -> float:
    """Differentiated light vs heavy hit-stun duration."""
    if heavy or is_kick or attack_momentum:
        return HIT_STUN_HEAVY
    return HIT_STUN_LIGHT


# =============================================================================
#  RC2: WEIGHT-CLASS LIFT CHECKS & SIGNATURE LEGEND TRAIT RULES
# =============================================================================

OVERHEAD_LIFT_MOVES: frozenset[str] = frozenset({
    "BODY SLAM",
    "VERTICAL SUPLEX",
    "POWERBOMB",
    "RAZOR'S EDGE",
    "F5",
    "GORILLA PRESS",
    "OUTSIDER'S EDGE",
    "JACKKNIFE POWERBOMB",
    "SYCHO POWERBOMB",
    "ATTITUDE ADJUSTMENT",
})


def check_heavy_lift_strain(
    atk_weight_class: str,
    def_weight_class: str,
    move_name: str,
    atk_stamina: float,
    def_damage: float,
) -> bool:
    """Return True when a fatigued cruiserweight fails to hoist a fresh super-heavyweight overhead."""
    return (
        atk_weight_class == "cruiser"
        and def_weight_class == "super_heavy"
        and move_name in OVERHEAD_LIFT_MOVES
        and atk_stamina < 30.0
        and def_damage < 35.0
    )


def trait_skill_reversal_window(trait: str) -> float:
    """Technical masters enjoy a slightly wider active throw-reversal timing window."""
    return 0.22 if trait == "technical_master" else 0.18


def trait_comeback_banner(roster_id: str) -> str:
    """Signature comeback callout for hulk_up legends."""
    rid = (roster_id or "").lower()
    if rid == "hogan":
        return "HULK UP!!"
    if rid == "warrior":
        return "WARRIOR RUSH!!"
    if rid == "cena":
        return "NEVER GIVE UP!!"
    return "FIGHTING SURGE!!"


# =============================================================================
#  SPRINT 2: 3-ZONE LIMB WEAR (HEAD / TORSO / LEGS) & WEIGHT-CLASS MOVE GATING
# =============================================================================

LIMB_ZONES: tuple[str, ...] = ("head", "torso", "legs")

MOVE_LIMB_TARGET: dict[str, str] = {
    # Head / Neck targeting
    "DDT": "head",
    "PILEDRIVER": "head",
    "HEADBUTT": "head",
    "SWINGING NECKBREAKER": "head",
    "EYE RAKE": "head",
    "STONE COLD STUNNER": "head",
    "SWEET CHIN MUSIC": "head",
    "DIAMOND CUTTER": "head",
    "SNAKE DDT": "head",
    "RUDE AWAKENING": "head",
    "SCORPION DEATH DROP": "head",
    "SCISSOR KICK": "head",
    "ISABEL'S EDGE": "head",
    "SNAPMARE": "head",
    "RUNNING LARIAT": "head",
    "lariat": "head",
    "BIG BOOT": "head",
    "big_boot": "head",
    "RUNNING BULLDOG": "head",
    "LOU THESZ PRESS": "head",
    "SNAP SUPLEX": "head",
    "GERMAN SUPLEX": "head",
    "RUSSIAN LEG SWEEP": "head",
    "punch": "head",
    "chair": "head",
    "bell_hammer": "head",
    # Legs / Lower-body targeting
    "ATOMIC DROP": "legs",
    "SHARPSHOOTER": "legs",
    "FIGURE-FOUR": "legs",
    "knee_drop": "legs",
    "stomp": "legs",
    # Torso / Back targeting
    "KNIFE-EDGE CHOP": "torso",
    "chop": "torso",
    "ARM DRAG": "torso",
    "FLYING DROPKICK": "torso",
    "dropkick_v2": "torso",
    "SHOULDER BLOCK": "torso",
    "shoulder_block": "torso",
    "SCOOP POWERSLAM": "torso",
    "SIDEWALK SLAM": "torso",
    "SAMOAN DROP": "torso",
    "BELLY-TO-BELLY SUPLEX": "torso",
    "FULL NELSON SLAM": "torso",
    "BODY SLAM": "torso",
    "BACKBREAKER": "torso",
    "VERTICAL SUPLEX": "torso",
    "SUPLEX": "torso",
    "BACK DROP": "torso",
    "HIP TOSS": "torso",
    "POWERBOMB": "torso",
    "SPINEBUSTER": "torso",
    "RAZOR'S EDGE": "torso",
    "SPEAR": "torso",
    "F5": "torso",
    "CHOKEHOLD": "torso",
    "ATOMIC LEG DROP": "torso",
    "MACHO ELBOW DROP": "torso",
    "EARTHQUAKE SPLASH": "torso",
    "BANZAI DROP": "torso",
    "GORILLA PRESS": "torso",
    "OUTSIDER'S EDGE": "torso",
    "JACKKNIFE POWERBOMB": "torso",
    "SYCHO POWERBOMB": "torso",
    "ROCK BOTTOM": "torso",
    "ATTITUDE ADJUSTMENT": "torso",
    "PERFECT-PLEX": "torso",
    "SLEEPER HOLD": "torso",
    "MILLION DOLLAR DREAM": "torso",
    "TORTURE RACK": "torso",
    "elbow_drop": "torso",
    "dive": "torso",
    "kendo_stick": "torso",
    "ladder": "torso",
}

FINISHER_LIMB_SYNERGY: dict[str, str] = {
    "SHARPSHOOTER": "legs",
    "FIGURE-FOUR": "legs",
    "STONE COLD STUNNER": "head",
    "SWEET CHIN MUSIC": "head",
    "DIAMOND CUTTER": "head",
    "SNAKE DDT": "head",
    "RUDE AWAKENING": "head",
    "SCORPION DEATH DROP": "head",
    "SCISSOR KICK": "head",
    "ISABEL'S EDGE": "head",
    "ATOMIC LEG DROP": "torso",
    "MACHO ELBOW DROP": "torso",
    "EARTHQUAKE SPLASH": "torso",
    "BANZAI DROP": "torso",
    "GORILLA PRESS": "torso",
    "OUTSIDER'S EDGE": "torso",
    "JACKKNIFE POWERBOMB": "torso",
    "SYCHO POWERBOMB": "torso",
    "ROCK BOTTOM": "torso",
    "ATTITUDE ADJUSTMENT": "torso",
    "PERFECT-PLEX": "torso",
    "SLEEPER HOLD": "torso",
    "MILLION DOLLAR DREAM": "torso",
    "TORTURE RACK": "torso",
}


def limb_zone_for_move(move_name: str, attacker_style: str = "") -> str:
    """Resolve which limb zone ('head', 'torso', 'legs') a move or strike wears down."""
    key = str(move_name or "").strip()
    if key in MOVE_LIMB_TARGET:
        return MOVE_LIMB_TARGET[key]
    up = key.upper()
    if up in MOVE_LIMB_TARGET:
        return MOVE_LIMB_TARGET[up]
    lo = key.lower()
    if lo == "kick":
        # Technical & dirty-tech legends chop the legs on kicks to set up Sharpshooter/Figure-Four!
        return "legs" if attacker_style in ("technical", "dirty_tech") else "torso"
    return "torso"


def finisher_limb_zone(finisher_name: str) -> str:
    """Return the limb zone ('head', 'torso', 'legs') that amplifies a wrestler's finisher."""
    return FINISHER_LIMB_SYNERGY.get(str(finisher_name or "").strip().upper(), "torso")


def limb_speed_mult(limb_legs: float) -> float:
    """Heavy leg wear (>=50%) introduces a subtle realistic limp up to -12% walk speed."""
    lv = max(0.0, min(100.0, float(limb_legs)))
    if lv < 50.0:
        return 1.0
    return 1.0 - 0.12 * ((lv - 50.0) / 50.0)


def limb_head_dizzy_mult(limb_head: float) -> float:
    """Heavy head wear (>=50%) amplifies dizzy accumulation up to +28%."""
    hv = max(0.0, min(100.0, float(limb_head)))
    if hv < 50.0:
        return 1.0
    return 1.0 + 0.28 * ((hv - 50.0) / 50.0)


def limb_submission_pressure(limb_val: float) -> tuple[float, float]:
    """Return (drain_mult, extra_hits_flag_weight): matching limb wear accelerates submission drain up to 1.32x."""
    lv = max(0.0, min(100.0, float(limb_val)))
    if lv < 40.0:
        return 1.0, 0.0
    t = (lv - 40.0) / 60.0
    return 1.0 + 0.32 * t, t


def limb_finisher_stun_bonus(limb_val: float) -> float:
    """Matching red limb wear (>=60%) adds up to +2.0s finisher stun."""
    lv = max(0.0, min(100.0, float(limb_val)))
    if lv < 60.0:
        return 0.0
    return 2.0 * ((lv - 60.0) / 40.0)


def can_use_dropkick(weight_class: str, speed_mult: float = 1.0) -> bool:
    """Super-heavyweights (Yokozuna, Earthquake, Nash, Sid) throw crushing Body Blocks instead of Dropkicks."""
    return str(weight_class or "heavy") in ("cruiser", "heavy") and float(speed_mult) >= 0.90


def can_use_big_boot(weight_class: str, ai_style: str = "") -> bool:
    """Heavyweights, super-heavyweights, and strikers execute the full-extension Standing/Running Big Boot."""
    return str(weight_class or "heavy") in ("heavy", "super_heavy") or str(ai_style or "") == "striker"


def can_use_running_bulldog(weight_class: str) -> bool:
    """Cruiserweights & heavyweights can execute the leaping Running Bulldog (faceplant prone knockdown)."""
    return str(weight_class or "heavy") in ("cruiser", "heavy")


def can_use_lou_thesz_press(ai_style: str, weight_class: str = "heavy") -> bool:
    """Brawlers & all-rounders (non-super-heavy) can trigger the Lou Thesz Press & Mounted Punches comeback."""
    return str(ai_style or "") in ("brawler", "allrounder") and str(weight_class or "heavy") != "super_heavy"


def resolve_shoulder_block_clash(
    atk_weight_class: str,
    def_weight_class: str,
    *,
    atk_power: float = 1.0,
    def_power: float = 1.0,
    defender_running: bool = False,
    defender_blocking: bool = False,
) -> str:
    """Resolve Pack 02 Shoulder Block / Running Tackle collision outcome.

    Returns 'attacker_wins', 'defender_armor_wins', or 'double_knockdown'.
    """
    mass_rank = {"cruiser": 1, "heavy": 2, "super_heavy": 3}
    atk_m = mass_rank.get(str(atk_weight_class or "heavy"), 2)
    def_m = mass_rank.get(str(def_weight_class or "heavy"), 2)
    if defender_blocking:
        return "defender_armor_wins"
    if def_m > atk_m and (defender_running or def_m >= 3):
        return "defender_armor_wins"
    if defender_running:
        if atk_m > def_m:
            return "attacker_wins"
        if abs(float(atk_power) - float(def_power)) < 0.08:
            return "double_knockdown"
        return "attacker_wins" if float(atk_power) > float(def_power) else "defender_armor_wins"
    return "attacker_wins"


def can_execute_pack03_lift(atk_weight_class: str, def_weight_class: str, move_id: str) -> tuple[bool, bool]:
    """Return (can_execute, uses_strain_pose) for Pack 03 heavy hoist moves (Scoop Powerslam / Samoan Drop).

    Cruisers cannot hoist super_heavyweights; heavyweights lifting super_heavyweights activate `pslam_strain_hold`.
    """
    if str(move_id or "").upper() in ("SCOOP POWERSLAM", "SAMOAN DROP"):
        awc = str(atk_weight_class or "heavy")
        dwc = str(def_weight_class or "heavy")
        if awc == "cruiser" and dwc == "super_heavy":
            return (False, False)
        if awc == "heavy" and dwc == "super_heavy":
            return (True, True)
    return (True, False)


def get_pack03_reversal_window_ticks(move_id: str) -> int:
    """Snap Suplex's explosive whip arc cuts defender reversal window to 7 ticks (0..6) vs standard 14."""
    if str(move_id or "").upper() == "SNAP SUPLEX":
        return 7
    return 14


def can_counter_runner_with_powerslam(ai_style: str, weight_class: str) -> bool:
    """Powerhouses, brawlers & all-rounders (heavy / super_heavy) can catch runners into SCOOP POWERSLAM."""
    return (
        str(ai_style or "") in ("powerhouse", "brawler", "allrounder")
        and str(weight_class or "heavy") in ("heavy", "super_heavy")
    )


TECHNICAL_BRIDGE_MASTERS: frozenset[str] = frozenset({
    "bret", "owen", "perfect", "flair", "hbk", "sting", "isabel", "dibiase", "rude",
})

BELLY_TO_BELLY_COUNTER_IDS: frozenset[str] = frozenset({
    "bret", "owen", "perfect", "warrior", "luger", "sid", "earthquake", "yokozuna", "cena", "booker",
})


def get_german_suplex_variant(roster_id: str, ai_style: str = "") -> str:
    """Return 'germ_bridge' for technical masters (extra dmg/mom) or 'germ_release' for powerhouses/brawlers."""
    if str(roster_id or "").lower() in TECHNICAL_BRIDGE_MASTERS or str(ai_style or "") == "technical":
        return "germ_bridge"
    return "germ_release"


def can_use_german_suplex(atk_weight_class: str, def_weight_class: str) -> bool:
    """Super-heavyweights use Back Drop / Full Nelson Slam instead; cruisers cannot German super-heavies."""
    awc = str(atk_weight_class or "heavy")
    dwc = str(def_weight_class or "heavy")
    if awc == "super_heavy":
        return False
    if awc == "cruiser" and dwc == "super_heavy":
        return False
    return True


def can_counter_runner_with_belly_to_belly(roster_id: str) -> bool:
    """Technicians and powerhouses who intercept incoming runners into BELLY-TO-BELLY SUPLEX."""
    return str(roster_id or "").lower() in BELLY_TO_BELLY_COUNTER_IDS


def can_use_full_nelson_slam(weight_class: str, ai_style: str = "") -> bool:
    """Powerhouses & heavy/super-heavy brawlers execute the dominant standing FULL NELSON SLAM."""
    return (
        str(weight_class or "heavy") in ("heavy", "super_heavy")
        and str(ai_style or "") in ("powerhouse", "brawler")
    )


def can_use_snapmare(weight_class: str) -> bool:
    """Super-heavyweights do not execute nimble Snapmare headlock takedowns."""
    return str(weight_class or "heavy") != "super_heavy"


def can_use_arm_drag(weight_class: str, speed_mult: float = 1.0) -> bool:
    """Cruiserweights & agile heavyweights can execute crisp Arm Drag takedowns & running counters."""
    wc = str(weight_class or "heavy")
    if wc == "cruiser":
        return True
    if wc == "super_heavy":
        return False
    return float(speed_mult) >= 0.96


def is_heavy_lariat(power_mult: float, weight_class: str = "heavy") -> bool:
    """Powerhouses (power >= 1.12) & super-heavyweights trigger the Heavyweight Lariat Flip-Bump."""
    return float(power_mult) >= 1.12 or str(weight_class or "heavy") == "super_heavy"


def can_hip_toss_target(atk_weight_class: str, def_weight_class: str, atk_power_mult: float = 1.0) -> bool:
    """Hip-tossing a super-heavyweight requires either super-heavy mass or powerhouse strength (>=1.12)."""
    if str(def_weight_class or "heavy") == "super_heavy" and str(atk_weight_class or "heavy") != "super_heavy":
        return float(atk_power_mult) >= 1.12
    return True


def can_use_springboard(weight_class: str) -> bool:
    """Super-heavyweights do not perform acrobatic springboard apron leaps."""
    return str(weight_class or "heavy") != "super_heavy"


def turnbuckle_perch_z(weight_class: str) -> float:
    """Super-heavyweights step to the 2nd rope (z=58) for Avalanche/Banzai drops instead of top-rope dives."""
    return 58.0 if str(weight_class or "heavy") == "super_heavy" else 96.0


# =============================================================================
#  5. LIGHTWEIGHT MATCH TELEMETRY RECORDER (PHASE 0 vs PHASE 3 INSTRUMENTATION)
# =============================================================================

@dataclass
class MatchTelemetry:
    """Tracks key feel, pacing, drama & fairness metrics across a match without affecting simulation."""
    input_response_ticks: list[int] = field(default_factory=list)
    strikes_started: int = 0
    strikes_landed: int = 0
    strikes_whiffed: int = 0
    grapples_started: int = 0
    grapple_stalemates: int = 0
    grapple_reversals: int = 0
    pins_started: int = 0
    pin_kickouts: int = 0
    near_falls_29: int = 0
    rope_breaks: int = 0
    finishers_hit: int = 0
    critical_finishers_hit: int = 0
    table_breaks: int = 0
    top_rope_dives: int = 0
    comeback_surges: int = 0
    distinct_moves: set[str] = field(default_factory=set)
    best_moment: str = ""
    best_moment_priority: int = 0
    down_durations: list[float] = field(default_factory=list)
    match_end_time: float = 0.0
    finish_reason: str = ""

    def record_move(self, move_name: str) -> None:
        if move_name:
            self.distinct_moves.add(str(move_name).upper())

    def record_moment(self, text: str, priority: int) -> None:
        if text and int(priority) >= self.best_moment_priority:
            self.best_moment = str(text)
            self.best_moment_priority = int(priority)

    def reset(self) -> None:
        self.input_response_ticks.clear()
        self.strikes_started = 0
        self.strikes_landed = 0
        self.strikes_whiffed = 0
        self.grapples_started = 0
        self.grapple_stalemates = 0
        self.grapple_reversals = 0
        self.pins_started = 0
        self.pin_kickouts = 0
        self.near_falls_29 = 0
        self.rope_breaks = 0
        self.finishers_hit = 0
        self.critical_finishers_hit = 0
        self.table_breaks = 0
        self.top_rope_dives = 0
        self.comeback_surges = 0
        self.distinct_moves.clear()
        self.best_moment = ""
        self.best_moment_priority = 0
        self.down_durations.clear()
        self.match_end_time = 0.0
        self.finish_reason = ""

    def summary(self) -> dict:
        avg_resp = (
            sum(self.input_response_ticks) / len(self.input_response_ticks)
            if self.input_response_ticks else 0.0
        )
        avg_down = (
            sum(self.down_durations) / len(self.down_durations)
            if self.down_durations else 0.0
        )
        return {
            "avg_input_response_ticks": round(avg_resp, 2),
            "strikes_started": self.strikes_started,
            "strikes_landed": self.strikes_landed,
            "strikes_whiffed": self.strikes_whiffed,
            "hit_rate": round(self.strikes_landed / max(1, self.strikes_started), 3),
            "grapples_started": self.grapples_started,
            "grapple_stalemates": self.grapple_stalemates,
            "grapple_reversals": self.grapple_reversals,
            "pins_started": self.pins_started,
            "pin_kickouts": self.pin_kickouts,
            "near_falls_29": self.near_falls_29,
            "rope_breaks": self.rope_breaks,
            "finishers_hit": self.finishers_hit,
            "critical_finishers_hit": self.critical_finishers_hit,
            "table_breaks": self.table_breaks,
            "top_rope_dives": self.top_rope_dives,
            "comeback_surges": self.comeback_surges,
            "distinct_moves": len(self.distinct_moves),
            "best_moment": self.best_moment,
            "avg_down_s": round(avg_down, 3),
            "match_end_time_s": round(self.match_end_time, 2),
            "finish_reason": self.finish_reason,
        }
