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
BACKPEDAL_SPEED_MULT: float = 0.88  # Agile opponent-facing backward footwork (like Pro Boxing)
FACING_LOCK_HYSTERESIS_X: float = 10.0  # Horizontal deadzone preventing rapid side-flip jitter at dx ~= 0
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
LEG_DROP_DUR: float = 44.0 / 60.0 # Pack 05 Standing/Running Leg Drop (44 ticks, z=46, impact t=22)
FIST_DROP_DUR: float = 46.0 / 60.0 # Pack 05 Bionic Elbow / Theatrical Fist Drop (46 ticks, z=34, impact t=25)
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
    if state == "leg_drop":
        return LEG_DROP_DUR if landed else (LEG_DROP_DUR + WHIFF_PENALTY_GROUND_DROP)
    if state == "fist_drop":
        return FIST_DROP_DUR if landed else (FIST_DROP_DUR + WHIFF_PENALTY_GROUND_DROP)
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
    "SHAKE RATTLE & ROLL": "head",
    "THE STROKE": "head",
    "THE WRITE-OFF": "head",
    "X-FACTOR": "head",
    "GO TO SLEEP": "head",
    "PEDIGREE": "head",
    "MANDIBLE CLAW": "head",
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
    "LEG DROP": "head",
    "leg_drop": "head",
    "FIST DROP": "head",
    "fist_drop": "head",
    "CORNER 10-PUNCH": "head",
    "HAIR-PULL MAT SLAM": "head",
    "HART ATTACK": "head",
    "TOMBSTONE PILEDRIVER": "head",
    "punch": "head",
    "chair": "head",
    "bell_hammer": "head",
    # Legs / Lower-body targeting
    "ATOMIC DROP": "legs",
    "BOSTON CRAB": "legs",
    "SHARPSHOOTER": "legs",
    "FIGURE-FOUR": "legs",
    "ANKLE LOCK": "legs",
    "knee_drop": "legs",
    "stomp": "legs",
    # Torso / Back targeting
    "CAMEL CLUTCH": "torso",
    "ABDOMINAL STRETCH": "torso",
    "LOW BLOW": "torso",
    "DOUBLE CLOTHESLINE": "torso",
    "CHOKESLAM": "torso",
    "STINGER SPLASH": "torso",
    "CORNER AVALANCHE": "torso",
    "SUPERPLEX": "torso",
    "FLYING CROSSBODY": "torso",
    "FROG SPLASH": "torso",
    "crossbody": "torso",
    "frog_splash": "torso",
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
    "ANVIL FLATTENER": "torso",
    "SHATTERED DREAMS": "torso",
    "BOSS MAN SLAM": "torso",
    "VOODOO SHOULDERBREAKER": "torso",
    "HOLLYWOOD LEG DROP": "torso",
    "WHOOPIE CUSHION": "torso",
    "RUNNING POWERSLAM": "torso",
    "JACKHAMMER": "torso",
    "GIANT ELBOW DROP": "torso",
    "COBRA CLUTCH": "torso",
    "CONVICT CHOKEHOLD": "torso",
    "elbow_drop": "torso",
    "dive": "torso",
    "kendo_stick": "torso",
    "ladder": "torso",
}

FINISHER_LIMB_SYNERGY: dict[str, str] = {
    "SHARPSHOOTER": "legs",
    "FIGURE-FOUR": "legs",
    "ANKLE LOCK": "legs",
    "STONE COLD STUNNER": "head",
    "SWEET CHIN MUSIC": "head",
    "DIAMOND CUTTER": "head",
    "SNAKE DDT": "head",
    "RUDE AWAKENING": "head",
    "SCORPION DEATH DROP": "head",
    "SCISSOR KICK": "head",
    "ISABEL'S EDGE": "head",
    "SHAKE RATTLE & ROLL": "head",
    "THE STROKE": "head",
    "THE WRITE-OFF": "head",
    "X-FACTOR": "head",
    "GO TO SLEEP": "head",
    "PEDIGREE": "head",
    "MANDIBLE CLAW": "head",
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
    "ANVIL FLATTENER": "torso",
    "SHATTERED DREAMS": "torso",
    "BOSS MAN SLAM": "torso",
    "VOODOO SHOULDERBREAKER": "torso",
    "HOLLYWOOD LEG DROP": "torso",
    "WHOOPIE CUSHION": "torso",
    "RUNNING POWERSLAM": "torso",
    "JACKHAMMER": "torso",
    "GIANT ELBOW DROP": "torso",
    "COBRA CLUTCH": "torso",
    "CONVICT CHOKEHOLD": "torso",
    "RAZOR'S EDGE": "torso",
    "F5": "torso",
    "CHOKESLAM": "torso",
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
    "angle", "cmpunk", "xpac", "jarrett", "doink",
})

BELLY_TO_BELLY_COUNTER_IDS: frozenset[str] = frozenset({
    "bret", "owen", "perfect", "warrior", "luger", "sid", "earthquake", "yokozuna", "cena", "booker",
    "angle", "lesnar", "goldberg", "bulldog", "anvil", "kane", "diesel", "andre",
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


PACK05_MIDMATCH_SUBMISSIONS: frozenset[str] = frozenset({
    "BOSTON CRAB",
    "CAMEL CLUTCH",
    "ABDOMINAL STRETCH",
})


def _attr_or_key(obj, key: str, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def can_use_pack05_ground_attack(attacker, move_id: str) -> bool:
    """Pack 05 ground drop eligibility: LEG DROP is cruiser/heavy only (distinct from Hogan's ATOMIC LEG DROP); FIST DROP is universal."""
    mid = str(move_id or "").strip().upper()
    wc = str(attacker if isinstance(attacker, str) else _attr_or_key(attacker, "weight_class", "heavy") or "heavy")
    if mid in ("LEG DROP", "LEG_DROP"):
        return wc in ("cruiser", "heavy")
    if mid in ("FIST DROP", "FIST_DROP"):
        return True
    return False


def get_available_midmatch_submission(attacker, victim, ring=None) -> str | None:
    """Select eligible Pack 05 mid-match wear submission based on archetype & target state (never consumes finisher momentum)."""
    style = str(_attr_or_key(attacker, "ai_style", "") or "")
    align = str(_attr_or_key(attacker, "alignment", "face") or "face")
    wc = str(_attr_or_key(attacker, "weight_class", "heavy") or "heavy")

    vic_state = str(_attr_or_key(victim, "state", "") or "")
    is_down = bool(_attr_or_key(victim, "is_down", False) or vic_state in ("down", "down_roll"))
    if not is_down:
        if style in ("technical", "dirty_tech"):
            return "ABDOMINAL STRETCH"
        return None

    down_prone = bool(_attr_or_key(victim, "down_prone", False))
    torso_w = float(_attr_or_key(victim, "limb_torso", _attr_or_key(victim, "torso_wear", 0.0)) or 0.0)
    legs_w = float(_attr_or_key(victim, "limb_legs", _attr_or_key(victim, "legs_wear", 0.0)) or 0.0)

    if (align == "heel" or style == "powerhouse" or wc == "super_heavy") and (down_prone or torso_w >= legs_w):
        return "CAMEL CLUTCH"
    if style in ("technical", "allrounder", "dirty_tech") or wc == "heavy":
        return "BOSTON CRAB"
    return None


def evaluate_pack05_submission_tick(sub_state, attacker, victim, ring, ref) -> dict:
    """Evaluate one deterministic 60 Hz Pack 05 mid-match submission rule check.

    Mid-match holds (`is_midmatch_sub=True`) never consume finisher momentum == 100 and never
    increment `telemetry.finishers_hit`. Dirty heels near ropes apply +35% rope-cheat pressure
    until caught by the Referee (`ref_whistle` + clean break + heel warning).
    """
    assert bool(getattr(sub_state, "is_midmatch_sub", False)) is True
    move_id = str(getattr(sub_state, "move_id", getattr(sub_state, "move_name", "")) or "").upper()
    pressure_mult = 1.0

    # Move 24: Camel Clutch prone synergy (+18%)
    if move_id == "CAMEL CLUTCH" and bool(getattr(sub_state, "started_from_prone", False)):
        pressure_mult *= 1.18

    # Move 25: Abdominal Stretch Dirty Heel Rope-Cheat mechanic
    if move_id == "ABDOMINAL STRETCH":
        ax = float(getattr(attacker, "x", 640.0))
        ay = float(getattr(attacker, "y", 360.0))
        near_ropes = False
        if ring is not None and hasattr(ring, "is_near_ropes"):
            try:
                near_ropes = bool(ring.is_near_ropes(ax, ay, margin=42.0))
            except TypeError:
                near_ropes = bool(ring.is_near_ropes(ax, ay))
        if str(getattr(attacker, "alignment", "face") or "face") == "heel" and near_ropes:
            ref_watching = False
            if ref is not None:
                if hasattr(ref, "is_looking_at"):
                    ref_watching = bool(ref.is_looking_at(attacker))
                elif hasattr(ref, "is_watching"):
                    ref_watching = bool(ref.is_watching(ax, ay))
            if not ref_watching:
                sub_state.contact_anchor = "rope_cheat"
                sub_state.current_pose = "ab_rope_cheat"
                sub_state.rope_cheat_active = True
                pressure_mult *= 1.35
            else:
                sub_state.rope_cheat_active = False
                return {
                    "action": "ref_rope_cheat_break",
                    "sfx": "ref_whistle",
                    "issue_heel_warning": True,
                    "attacker_end_pose": "hit_stagger",
                    "victim_end_pose": "idle",
                }
        else:
            sub_state.rope_cheat_active = False

    # Move 25: Classic Hip-Toss escape counter on Abdominal Stretch
    if move_id == "ABDOMINAL STRETCH" and bool(getattr(sub_state, "escape_triggered", False)):
        return {
            "action": "hip_toss_counter",
            "sfx": "slam",
            "attacker_end_pose": "fall",
            "victim_end_pose": "hiptoss_hurl",
            "counter_damage_to_attacker": 2.4,
        }

    failed_wins = int(getattr(sub_state, "failed_escape_windows", getattr(sub_state, "sub_misses", 0)) or 0)
    vic_dmg = float(getattr(victim, "damage", 0.0) or 0.0)
    can_tap = (vic_dmg >= 75.0) or (failed_wins >= 3)
    return {
        "action": "hold_tick",
        "pressure_mult": pressure_mult,
        "allow_tapout": can_tap,
        "consume_finisher_momentum": False,
        "record_finisher_telemetry": False,
    }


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


SUPER_HEAVY_IDS: frozenset[str] = frozenset({"yokozuna", "earthquake", "nash", "sid"})


def _is_super_heavy_actor(attacker) -> bool:
    wc = str(_attr_or_key(attacker, "weight_class", "heavy") or "heavy")
    aid = str(_attr_or_key(attacker, "roster_id", _attr_or_key(attacker, "id", "")) or "").lower()
    return wc == "super_heavy" or aid in SUPER_HEAVY_IDS


def can_use_pack06_move(attacker, move_id: str) -> bool:
    """Pack 06 weight-class & alignment gating (preserves Sprint 2 super_heavy aerial limits)."""
    mid = str(move_id or "").strip().upper()
    is_sh = _is_super_heavy_actor(attacker)
    wc = str(_attr_or_key(attacker, "weight_class", "heavy") or "heavy")
    align = str(_attr_or_key(attacker, "alignment", "face") or "face")
    style = str(_attr_or_key(attacker, "ai_style", "") or "")

    if mid in ("STINGER SPLASH", "CORNER AVALANCHE"):
        return True
    if mid == "CORNER 10-PUNCH":
        return (not is_sh) and align in ("face", "tweener")
    if mid == "SUPERPLEX":
        return not is_sh
    if mid == "FLYING CROSSBODY":
        return (not is_sh) and can_use_springboard(wc)
    if mid == "FROG SPLASH":
        if is_sh:
            return False
        return wc == "cruiser" or style in ("highflyer", "allrounder", "technical")
    return False


def get_corner_splash_branch(attacker) -> str:
    """Super-heavyweights execute low-altitude CORNER AVALANCHE; cruiser/heavy execute leaping STINGER SPLASH."""
    return "CORNER AVALANCHE" if _is_super_heavy_actor(attacker) else "STINGER SPLASH"


def resolve_top_rope_dive_variant(attacker, victim, button: str) -> str:
    """Resolve top-rope dive variant while preserving Sprint 2 super-heavyweight 2nd-rope gating.

    - super_heavy at 2nd rope (z == 58.0) -> "2ND ROPE SPLASH"
    - Button A vs standing foe -> "FLYING CROSSBODY" (counterable by Genesis try_midair_catch!)
    - Button B vs downed foe   -> "FROG SPLASH" (or "DIVING ELBOW" fallback)
    """
    if _is_super_heavy_actor(attacker):
        return "2ND ROPE SPLASH"
    vic_state = str(_attr_or_key(victim, "state", "") or "") if victim is not None else ""
    is_down = bool(_attr_or_key(victim, "is_down", False) or vic_state in ("down", "down_roll")) if victim is not None else False
    btn_u = str(button or "").upper()
    if btn_u == "A" and not is_down and can_use_pack06_move(attacker, "FLYING CROSSBODY"):
        return "FLYING CROSSBODY"
    if btn_u == "B" and is_down and can_use_pack06_move(attacker, "FROG SPLASH"):
        return "FROG SPLASH"
    return "DIVING ELBOW"


def apply_superplex_self_sell(attacker, self_dmg: float = 2.2) -> float:
    """Apply 2.2 self-sell damage to attacker on Top-Rope Superplex, strictly capped at 98.0 (never self-KOs!)."""
    cur = float(getattr(attacker, "damage", 0.0) or 0.0)
    new_dmg = min(98.0, cur + float(self_dmg))
    attacker.damage = new_dmg
    return new_dmg


DIRTY_HEEL_IDS: frozenset[str] = frozenset({"flair", "piper", "dibiase", "jake", "rude", "hall", "owen"})
FOUL_MOVE_IDS: frozenset[str] = frozenset({"LOW BLOW", "EYE RAKE"})


def resolve_foul_impact(move_id: str, attacker, defender, ref, dq_enabled: bool) -> dict:
    """Sprint 2 & Pack 07 Ref-watched 2-strike DQ & dirty_heel behind-the-ref momentum bonus.

    Applies identically to LOW BLOW and EYE RAKE on primary impact tick.
    """
    mid = str(move_id or "").strip().upper()
    aid = str(_attr_or_key(attacker, "roster_id", _attr_or_key(attacker, "id", "")) or "").lower()
    align = str(_attr_or_key(attacker, "alignment", "face") or "face")
    trait = str(_attr_or_key(attacker, "trait", "") or "")
    is_dirty_heel = (align == "heel") or (trait == "dirty_heel") or (aid in DIRTY_HEEL_IDS)

    ref_watching = False
    if ref is not None and not bool(getattr(ref, "is_bumped", False)):
        if hasattr(ref, "is_watching"):
            try:
                ref_watching = bool(ref.is_watching(float(getattr(attacker, "x", 640.0)), float(getattr(attacker, "y", 360.0))))
            except TypeError:
                ref_watching = bool(ref.is_watching(attacker, defender))

    # Preserve Sprint 2 `id(wrestler)` key on real Wrestlers while supporting dummy `.team` unit mocks!
    warn_key = getattr(attacker, "team", id(attacker))
    if ref_watching and dq_enabled:
        ref.dq_warnings[warn_key] = ref.dq_warnings.get(warn_key, 0) + 1
        strikes = ref.dq_warnings[warn_key]
        return {
            "sfx": "ref_whistle",
            "dq_triggered": strikes >= 2,
            "dq_warning_count": strikes,
            "dirty_heel_bonus": 0.0,
            "commentary": "grapple_foul",
        }

    bonus = 6.0 if (is_dirty_heel and mid == "LOW BLOW") else (4.0 if is_dirty_heel else 0.0)
    return {
        "sfx": "crowd_boo",
        "dq_triggered": False,
        "dq_warning_count": ref.dq_warnings.get(warn_key, 0) if ref is not None else 0,
        "dirty_heel_bonus": bonus,
        "commentary": "grapple_foul",
    }


def try_corner_double_team(legal_attacker, partner, defender, ring, match_mode: str) -> str | None:
    """Tag Team corner double-team activation near own team corner while partner is on apron.

    - If legal_attacker.momentum >= 75.0 -> triggers 'HART ATTACK' (consumes 50.0 momentum).
    - Otherwise -> triggers 'DOUBLE CLOTHESLINE'.
    """
    if str(match_mode or "").upper() != "TAG TEAM" or partner is None or getattr(partner, "role", "") != "apron":
        return None
    team_id = int(getattr(legal_attacker, "team_id", getattr(legal_attacker, "team", 0)) or 0)
    if ring is None or not hasattr(ring, "is_near_team_corner"):
        return None
    # WRC7.2: either man at the attacker's corner (the HUD's "cornered enemy": a man backed into the
    # corner where the partner can reach him), not only the attacker standing there
    att_in = ring.is_near_team_corner(float(getattr(legal_attacker, "x", 640.0)), float(getattr(legal_attacker, "y", 360.0)), team_id)
    def_in = defender is not None and ring.is_near_team_corner(float(getattr(defender, "x", 640.0)), float(getattr(defender, "y", 360.0)), team_id)
    if not (att_in or def_in):
        return None
    if float(getattr(legal_attacker, "momentum", 0.0) or 0.0) >= 75.0:
        return "HART ATTACK"
    return "DOUBLE CLOTHESLINE"


def execute_hart_attack_resources(legal_attacker, telemetry) -> None:
    """Consume 50.0 Legal momentum (distinct from solo 100%) and credit Tag Team Finisher telemetry."""
    legal_attacker.momentum = max(0.0, float(getattr(legal_attacker, "momentum", 0.0) or 0.0) - 50.0)
    if telemetry is not None:
        telemetry.finishers_hit += 1


CHOKESLAM_ELIGIBLE_IDS: frozenset[str] = frozenset({"nash", "sid", "yokozuna", "earthquake", "hall", "luger"})
TOMBSTONE_ELIGIBLE_IDS: frozenset[str] = frozenset({"sid", "sting", "nash"})


def can_use_chokeslam(actor) -> bool:
    """Super-heavyweights and tall heavy powerhouses (nash, sid, yokozuna, earthquake, hall, luger)."""
    aid = str(_attr_or_key(actor, "roster_id", _attr_or_key(actor, "id", "")) or "").lower()
    if aid in CHOKESLAM_ELIGIBLE_IDS:
        return True
    return str(_attr_or_key(actor, "weight_class", "") or "").lower() == "super_heavy"


def can_use_tombstone(actor) -> bool:
    """Tall heavy/super-heavy phenom & powerhouse presets (sid, sting, nash, or CAL powerhouse/brawler)."""
    aid = str(_attr_or_key(actor, "roster_id", _attr_or_key(actor, "id", "")) or "").lower()
    if aid in TOMBSTONE_ELIGIBLE_IDS:
        return True
    is_cal = bool(_attr_or_key(actor, "is_custom", False) or aid.startswith("cal_"))
    wc = str(_attr_or_key(actor, "weight_class", "") or "").lower()
    style = str(_attr_or_key(actor, "ai_style", "") or "").lower()
    return is_cal and wc in ("heavy", "super_heavy") and style in ("powerhouse", "brawler")


def can_chain_tombstone_pin(move_name: str, move_tick: int, pin_pressed: bool) -> bool:
    """Allow pressing X at t >= 58 during Tombstone release to chain into tomb_pin_cross (zero auto-pin!)."""
    return str(move_name or "").upper() == "TOMBSTONE PILEDRIVER" and int(move_tick) >= 58 and bool(pin_pressed)


def is_scm_exhausted(actor) -> bool:
    """Trigger dramatic scm_exhaust_drop flavor pose on Sweet Chin Music recovery when worn down."""
    stam = float(_attr_or_key(actor, "stamina", 100.0) or 0.0)
    dmg = float(_attr_or_key(actor, "damage", 0.0) or 0.0)
    return stam < 25.0 or dmg >= 75.0


def can_trigger_cutter_outta_nowhere(defender, attacker) -> bool:
    """Allow DDP (or any wrestler with finisher_name == 'DIAMOND CUTTER') at momentum >= 100%
    to counter an incoming running or diving opponent straight into 'DIAMOND CUTTER'.
    """
    fin_name = str(_attr_or_key(defender, "finisher_name", _attr_or_key(defender, "finisher", "")) or "").upper()
    if fin_name != "DIAMOND CUTTER":
        return False
    if float(_attr_or_key(defender, "momentum", 0.0) or 0.0) < 100.0:
        return False
    if bool(_attr_or_key(defender, "is_down", False)) or bool(_attr_or_key(defender, "is_stunned", False)):
        return False
    if hasattr(defender, "can_act") and not defender.can_act():
        return False
    atk_state = str(_attr_or_key(attacker, "state", "") or "").lower()
    is_running = bool(_attr_or_key(attacker, "is_running", False)) or atk_state in ("rope_run", "rope_rebound", "run")
    is_diving = bool(_attr_or_key(attacker, "is_diving", False)) or atk_state in ("dive", "top_rope_dive", "flying_crossbody", "frog_splash")
    return is_running or is_diving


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
