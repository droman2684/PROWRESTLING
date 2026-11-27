"""Data-Driven Front Grapple v2 System (Tier 1 Low + Tier 2 Medium Opponent Damage).

Implements both `grapple_animation_spec.md` (Step 1 Low Opponent Damage) and
`medium_damage_grapple_spec.md` (Step 2 Medium Opponent Damage) on the authoritative 60 Hz engine:

Locked Controller Mapping (determined by DEFENDER's accumulated damage):
  - Low Opponent Damage  (0% <= dmg < 33%):
      A -> BODY SLAM       (54 ticks / 900 ms,  primary impact tick 34)
      B -> BACKBREAKER     (65 ticks / 1083 ms, knee impact tick 34, soft mat tick 49 [0 extra dmg])
      X -> DDT             (67 ticks / 1117 ms, staged impact tick 31, grounded recovery 34..66)
      Y -> IRISH WHIP      (26 ticks / 433 ms,  defender released to independent `rope_run` at tick 18)
  - Medium Opponent Damage (33% <= dmg < 66%, and >= 66% until High tier is explicitly defined):
      A -> VERTICAL SUPLEX (66 ticks / 1100 ms, primary impact tick 34, grounded recovery 36..65)
      B -> PILEDRIVER      (72 ticks / 1200 ms, seated impact tick 36, rollover mat tick 49 [0 dmg])
      X -> HEADBUTT        (30 ticks / 500 ms,  forehead contact tick 11, standing stagger handoff)
      Y -> IRISH WHIP      (26 ticks / 433 ms,  IDENTICAL shared move ID & spec as Low tier!)

Note on Spec §1 `C` vs `X` binding:
  The repository defines 4 logical face buttons (A/B/X/Y; no distinct logical C action, and P1
  keyboard key `C` already maps to logical `X`). Medium-tier Headbutt is isolated inside
  `DEFAULT_TIER_GRAPPLE_LOADOUTS["MEDIUM"]["X"]` so it can be re-mapped purely in data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from move_engine import MoveFrameState

REFERENCE_TICK_RATE = 60
BUTTON_PRIORITY: tuple[str, ...] = ("A", "B", "X", "Y")
DAMAGE_TIERS: tuple[str, ...] = ("LIGHT", "MEDIUM", "HEAVY", "CRITICAL")


@dataclass
class DamageTierConfig:
    """Configurable accumulated-damage tier boundaries (0..100 scale, strictly ascending)."""

    medium_threshold: float = 33.0     # 0 .. <33% = LOW/LIGHT; 33 .. <66% = MEDIUM
    high_threshold: float = 66.0       # 66 .. <85% = HIGH/HEAVY
    critical_threshold: float = 85.0   # 85 .. 100% = CRITICAL (universal grapple finishers)
    high_tier_active: bool = True      # True -> High tier activates Powerbomb / Spinebuster / Swinging Neckbreaker
    critical_tier_active: bool = True  # True -> Critical tier activates Razor's Edge / Spear / F5


ACTIVE_DAMAGE_TIER_CONFIG = DamageTierConfig()


def get_damage_tier_config() -> DamageTierConfig:
    return ACTIVE_DAMAGE_TIER_CONFIG


def set_damage_tier_config(
    *,
    medium_threshold: float | None = None,
    high_threshold: float | None = None,
    critical_threshold: float | None = None,
    high_tier_active: bool | None = None,
    critical_tier_active: bool | None = None,
) -> DamageTierConfig:
    if medium_threshold is not None:
        ACTIVE_DAMAGE_TIER_CONFIG.medium_threshold = max(0.0, min(100.0, float(medium_threshold)))
    if high_threshold is not None:
        ACTIVE_DAMAGE_TIER_CONFIG.high_threshold = max(
            ACTIVE_DAMAGE_TIER_CONFIG.medium_threshold,
            min(100.0, float(high_threshold)),
        )
    if critical_threshold is not None:
        ACTIVE_DAMAGE_TIER_CONFIG.critical_threshold = max(
            ACTIVE_DAMAGE_TIER_CONFIG.high_threshold,
            min(100.0, float(critical_threshold)),
        )
    if high_tier_active is not None:
        ACTIVE_DAMAGE_TIER_CONFIG.high_tier_active = bool(high_tier_active)
    if critical_tier_active is not None:
        ACTIVE_DAMAGE_TIER_CONFIG.critical_tier_active = bool(critical_tier_active)
    return ACTIVE_DAMAGE_TIER_CONFIG


# Step-1 Low-Damage Move Set (preserved identically!)
DEFAULT_FRONT_GRAPPLE_LOADOUT: dict[str, str] = {
    "A": "BODY SLAM",
    "B": "BACKBREAKER",
    "X": "DDT",
    "Y": "IRISH WHIP",
}

# Step-2 Medium-Damage Move Set (locked spec mapping; Y shares exact identical "IRISH WHIP"!)
MEDIUM_FRONT_GRAPPLE_LOADOUT: dict[str, str] = {
    "A": "VERTICAL SUPLEX",
    "B": "PILEDRIVER",
    "X": "HEADBUTT",
    "Y": "IRISH WHIP",
}

# Step-3 High-Damage Move Set (locked master mapping; Y shares exact identical "IRISH WHIP"!)
HIGH_FRONT_GRAPPLE_LOADOUT: dict[str, str] = {
    "A": "POWERBOMB",
    "B": "SPINEBUSTER",
    "X": "SWINGING NECKBREAKER",
    "Y": "IRISH WHIP",
}

# Step-4 Critical-Damage Universal Grapple Finishers (locked master mapping; Y shares exact identical "IRISH WHIP"!)
CRITICAL_FRONT_GRAPPLE_LOADOUT: dict[str, str] = {
    "A": "RAZOR'S EDGE",
    "B": "SPEAR",
    "X": "F5",
    "Y": "IRISH WHIP",
}

# Configurable data-driven tier table across all 4 damage tiers
DEFAULT_TIER_GRAPPLE_LOADOUTS: dict[str, dict[str, str]] = {
    "LIGHT": dict(DEFAULT_FRONT_GRAPPLE_LOADOUT),
    "LOW": dict(DEFAULT_FRONT_GRAPPLE_LOADOUT),
    "MEDIUM": dict(MEDIUM_FRONT_GRAPPLE_LOADOUT),
    "HEAVY": dict(HIGH_FRONT_GRAPPLE_LOADOUT),
    "HIGH": dict(HIGH_FRONT_GRAPPLE_LOADOUT),
    "CRITICAL": dict(CRITICAL_FRONT_GRAPPLE_LOADOUT),
}

# Exposed per-move tuning defaults reusing existing MOVE_DEFS equivalent / balanced progression
MEDIUM_MOVE_DAMAGE_DEFAULTS: dict[str, float] = {
    "VERTICAL SUPLEX": 4.0,
    "PILEDRIVER": 5.4,
    "HEADBUTT": 3.2,
    "IRISH WHIP": 0.0,
}

HIGH_MOVE_DAMAGE_DEFAULTS: dict[str, float] = {
    "POWERBOMB": 6.6,
    "SPINEBUSTER": 6.0,
    "SWINGING NECKBREAKER": 5.6,
    "IRISH WHIP": 0.0,
}

CRITICAL_MOVE_DAMAGE_DEFAULTS: dict[str, float] = {
    "RAZOR'S EDGE": 8.4,
    "SPEAR": 7.6,
    "F5": 8.0,
    "IRISH WHIP": 0.0,
}

FRONT_GRAPPLE_V2_MOVES: frozenset[str] = frozenset(
    set(DEFAULT_FRONT_GRAPPLE_LOADOUT.values())
    | set(MEDIUM_FRONT_GRAPPLE_LOADOUT.values())
    | set(HIGH_FRONT_GRAPPLE_LOADOUT.values())
    | set(CRITICAL_FRONT_GRAPPLE_LOADOUT.values())
)


@dataclass(frozen=True)
class MoveSelectionSnapshot:
    """Immutable snapshot captured ONCE when a front-grapple command is accepted."""

    move_id: str
    input_btn: str
    defender_damage: float
    damage_tier: str
    attacker_id: str
    defender_id: str
    facing: str
    anchor_x: float
    anchor_y: float
    accept_tick: int = 0


def normalize_accumulated_damage(target_damage: float) -> float:
    """Normalize defender's accumulated damage onto [0.0, 100.0]."""
    return max(0.0, min(100.0, float(target_damage)))


def classify_damage_tier(
    target_damage: float,
    *,
    config: DamageTierConfig | None = None,
) -> str:
    """Bucket defender's accumulated damage into LIGHT (<33%), MEDIUM (33..<66%), HEAVY (66..<85%), CRITICAL (>=85%)."""
    cfg = config if config is not None else ACTIVE_DAMAGE_TIER_CONFIG
    d = normalize_accumulated_damage(target_damage)
    if cfg.critical_tier_active and d >= cfg.critical_threshold:
        return "CRITICAL"
    if d >= cfg.high_threshold:
        return "HEAVY"
    if d >= cfg.medium_threshold:
        return "MEDIUM"
    return "LIGHT"


def classify_damage_tier_label(
    target_damage: float,
    *,
    config: DamageTierConfig | None = None,
) -> str:
    """Human/spec label alias returning 'LOW', 'MEDIUM', 'HIGH', or 'CRITICAL'."""
    t = classify_damage_tier(target_damage, config=config)
    if t == "CRITICAL":
        return "CRITICAL"
    return "LOW" if t == "LIGHT" else ("HIGH" if t == "HEAVY" else "MEDIUM")


def arbitrate_grapple_buttons(buttons: list[str] | tuple[str, ...]) -> str | None:
    """Deterministic A > B > X > Y arbitration for simultaneous front-grapple inputs."""
    present = {b for b in buttons if b in BUTTON_PRIORITY}
    for b in BUTTON_PRIORITY:
        if b in present:
            return b
    return None


# RC2: Dedicated Rear Waistlock Grapple Defaults (used whenever grapple_stance == "rear")
DEFAULT_REAR_GRAPPLE_LOADOUT: dict[str, str] = {
    "A": "BACK DROP",
    "B": "ATOMIC DROP",
    "X": "SUPLEX",
    "Y": "IRISH WHIP",
}

REAR_STYLE_GRAPPLE_LOADOUTS: dict[str, dict[str, str]] = {
    "technical":  {"A": "SUPLEX",    "B": "ATOMIC DROP", "X": "BACKBREAKER",          "Y": "IRISH WHIP"},
    "dirty_tech": {"A": "BACK DROP", "B": "ATOMIC DROP", "X": "CHOKEHOLD",            "Y": "IRISH WHIP"},
    "powerhouse": {"A": "BACK DROP", "B": "BACKBREAKER", "X": "POWERBOMB",            "Y": "IRISH WHIP"},
    "brawler":    {"A": "BACK DROP", "B": "ATOMIC DROP", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"},
    "highflyer":  {"A": "SUPLEX",    "B": "ATOMIC DROP", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"},
    "allrounder": {"A": "SUPLEX",    "B": "ATOMIC DROP", "X": "BACKBREAKER",          "Y": "IRISH WHIP"},
    "striker":    {"A": "SUPLEX",    "B": "ATOMIC DROP", "X": "SWINGING NECKBREAKER", "Y": "IRISH WHIP"},
}


def resolve_rear_grapple_move(
    btn: str,
    *,
    wrestler_id: str | None = None,
    target_damage: float = 0.0,
    roster_entry: dict[str, Any] | None = None,
    config: DamageTierConfig | None = None,
) -> str:
    """Resolve logical button (A/B/X/Y) for a Rear Waistlock Grapple based on legend kit & defender damage."""
    b = btn if btn in DEFAULT_REAR_GRAPPLE_LOADOUT else "A"
    cfg = config if config is not None else ACTIVE_DAMAGE_TIER_CONFIG
    tier = classify_damage_tier(target_damage, config=cfg)
    tier_lbl = classify_damage_tier_label(target_damage, config=cfg)
    tier_aliases = (tier, tier_lbl)

    if roster_entry is not None:
        rear_map = roster_entry.get("rear_grapple_loadout")
        if isinstance(rear_map, dict):
            for t_key in tier_aliases:
                t_sub = rear_map.get(t_key)
                if isinstance(t_sub, dict) and b in t_sub:
                    return str(t_sub[b])
            if b in rear_map and isinstance(rear_map[b], str):
                return str(rear_map[b])
        style = str(roster_entry.get("ai_style", ""))
        if style in REAR_STYLE_GRAPPLE_LOADOUTS:
            return REAR_STYLE_GRAPPLE_LOADOUTS[style][b]

    return DEFAULT_REAR_GRAPPLE_LOADOUT[b]


def resolve_front_grapple_move(
    btn: str,
    *,
    wrestler_id: str | None = None,
    target_damage: float = 0.0,
    roster_entry: dict[str, Any] | None = None,
    config: DamageTierConfig | None = None,
    use_signature_loadout: bool = False,
) -> str:
    """Resolve logical front-grapple button (A/B/X/Y) from defender's accumulated damage tier.

    No directional input or extra confirmation is required.
    """
    b = btn if btn in DEFAULT_FRONT_GRAPPLE_LOADOUT else "A"
    cfg = config if config is not None else ACTIVE_DAMAGE_TIER_CONFIG
    tier = classify_damage_tier(target_damage, config=cfg)
    tier_lbl = classify_damage_tier_label(target_damage, config=cfg)
    tier_aliases = (tier, tier_lbl)

    if roster_entry is not None:
        loadout = roster_entry.get("grapple_loadout")
        if isinstance(loadout, dict):
            for t_key in tier_aliases:
                tier_map = loadout.get(t_key)
                if isinstance(tier_map, dict) and b in tier_map:
                    return str(tier_map[b])
            if b in loadout and isinstance(loadout[b], str):
                return str(loadout[b])
        if use_signature_loadout:
            sig_loadout = roster_entry.get("signature_grapple_loadout")
            if isinstance(sig_loadout, dict):
                for t_key in tier_aliases:
                    tier_map = sig_loadout.get(t_key)
                    if isinstance(tier_map, dict) and b in tier_map:
                        return str(tier_map[b])

    # Default locked 4-tier mapping with graceful fallback toggles for lower-tier test compatibility
    if tier == "CRITICAL" and not cfg.critical_tier_active:
        eff_tier = "HEAVY" if cfg.high_tier_active else "MEDIUM"
    elif tier == "HEAVY" and not cfg.high_tier_active:
        eff_tier = "MEDIUM"
    else:
        eff_tier = tier
    return DEFAULT_TIER_GRAPPLE_LOADOUTS.get(eff_tier, DEFAULT_FRONT_GRAPPLE_LOADOUT)[b]


def build_move_selection_snapshot(
    btn: str,
    *,
    attacker_id: str,
    defender_id: str,
    defender_damage: float,
    facing: str,
    anchor_x: float,
    anchor_y: float,
    roster_entry: dict[str, Any] | None = None,
    accept_tick: int = 0,
    config: DamageTierConfig | None = None,
) -> MoveSelectionSnapshot:
    """Resolve and freeze a front-grapple move selection once on input acceptance."""
    d_norm = normalize_accumulated_damage(defender_damage)
    tier_lbl = classify_damage_tier_label(d_norm, config=config)
    move_id = resolve_front_grapple_move(
        btn,
        wrestler_id=attacker_id,
        target_damage=d_norm,
        roster_entry=roster_entry,
        config=config,
    )
    return MoveSelectionSnapshot(
        move_id=move_id,
        input_btn=btn,
        defender_damage=d_norm,
        damage_tier=tier_lbl,
        attacker_id=attacker_id,
        defender_id=defender_id,
        facing=facing,
        anchor_x=float(anchor_x),
        anchor_y=float(anchor_y),
        accept_tick=int(accept_tick),
    )


@dataclass(frozen=True)
class TickPoseRow:
    """Inclusive 60 Hz tick pose-pair entry matching grapple specs."""

    t0: int
    t1: int
    atk_pose: str
    vic_pose: str
    atk_f: float               # Attacker local +F (forward) root offset in 1280x720 world units
    atk_u: float               # Attacker local +U (elevation above mat)
    vic_f: float               # Authored fallback defender local +F root offset
    vic_u: float               # Authored fallback defender local +U elevation
    atk_in_front: bool = True
    vic_same_facing: bool = False
    contact: tuple[str, str] | None = None  # (attacker_anchor_key, defender_anchor_key)
    contact_bias: tuple[float, float] = (0.0, 0.0)  # Fine (+F, +U) clearance offset
    defender_owned: bool = True
    trail: bool = False
    grip: str = "none"
    atk_l: float = 0.0         # Optional lateral (+L) ring-plane depth arc for rotational throws
    vic_l: float = 0.0


@dataclass(frozen=True)
class PairedMoveSpec:
    """Authoritative tick-based paired animation specification."""

    move_id: str
    input_btn: str
    end_tick: int                          # Exclusive end tick at 60 Hz
    primary_impact_tick: int | None        # Exact tick where damage & primary impact fire ONCE
    secondary_landing_tick: int | None     # Optional soft mat drop/rollover (zero extra damage)
    defender_release_tick: int | None      # Optional early defender release (e.g. Irish Whip t=18)
    attacker_end_state: str
    defender_end_state: str
    sfx_ticks: tuple[tuple[int, str], ...]
    poses: tuple[TickPoseRow, ...]
    multi_impact_ticks: tuple[tuple[int, float, str, str], ...] = ()  # Optional extra hit ticks: (tick, base_dmg, sfx_cue, limb_zone)

    def row_at_tick(self, tick: int) -> TickPoseRow:
        t = max(0, min(self.end_tick - 1, int(tick)))
        for row in self.poses:
            if row.t0 <= t <= row.t1:
                return row
        return self.poses[-1]


# =============================================================================
#  TIER-1 LOW-DAMAGE 60 Hz TICK TABLES (1:1 WITH grapple_animation_spec.md — UNCHANGED!)
# =============================================================================

BODY_SLAM_SPEC = PairedMoveSpec(
    move_id="BODY SLAM",
    input_btn="A",
    end_tick=54,
    primary_impact_tick=34,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (14, "lift"), (34, "slam"), (37, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",    "grapple_lock",       -30.0, 0.0,  30.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "scoop_crouch",    "grapple_headlock_vic",-22.0, 0.0,  22.0,  0.0, True,  False, ("upper_hand", "upper_back"), (0.0,  0.0), True, False, "waist"),
        TickPoseRow(6,  8,  "scoop_crouch",    "vic_cradled",        -16.0, 0.0,  14.0, 14.0, False, False, ("upper_hand", "mid_back"),   (0.0, -4.0), True, False, "waist"),
        TickPoseRow(9,  11, "fg_scoop_lift",   "vic_cradled",        -12.0, 0.0,  10.0, 34.0, False, False, ("chest_cradle", "mid_back"), (2.0, -6.0), True, False, "cradle"),
        TickPoseRow(12, 14, "fg_scoop_lift",   "vic_cradled",        -10.0, 0.0,   6.0, 56.0, False, False, ("chest_cradle", "mid_back"), (2.0,  0.0), True, False, "cradle"),
        TickPoseRow(15, 17, "fg_cradle_hold",  "vic_overhead_flat",   -8.0, 0.0,   4.0, 74.0, False, False, ("chest_cradle", "mid_back"), (4.0,  4.0), True, False, "cradle"),
        TickPoseRow(18, 21, "fg_cradle_hold",  "vic_overhead_flat",   -8.0, 0.0,   6.0, 82.0, False, False, ("chest_cradle", "mid_back"), (4.0,  8.0), True, False, "cradle"),
        TickPoseRow(22, 24, "fg_slam_release", "fg_vic_bs_descend",   -4.0, 0.0,  30.0, 62.0, False, False, None,                         (0.0,  0.0), True, True,  "cradle"),
        TickPoseRow(25, 27, "fg_slam_release", "fg_vic_bs_descend",    0.0, 0.0,  44.0, 40.0, False, False, None,                         (0.0,  0.0), True, True,  "none"),
        TickPoseRow(28, 30, "fg_slam_release", "fg_vic_bs_descend",    2.0, 0.0,  54.0, 22.0, True,  False, None,                         (0.0,  0.0), True, True,  "none"),
        TickPoseRow(31, 33, "slam_drive",      "fg_vic_bs_descend",    0.0, 0.0,  58.0,  8.0, True,  False, None,                         (0.0,  0.0), True, True,  "none"),
        TickPoseRow(34, 36, "slam_drive",      "vic_mat_bounce",      -4.0, 0.0,  62.0,  0.0, True,  False, None,                         (0.0,  0.0), True, False, "none"),
        TickPoseRow(37, 39, "fg_scoop_lift",   "vic_mat_bounce",     -12.0, 0.0,  72.0, 14.0, True,  False, None,                         (0.0,  0.0), True, False, "none"),
        TickPoseRow(40, 44, "grapple_lock",    "down",               -20.0, 0.0,  78.0,  0.0, True,  False, None,                         (0.0,  0.0), True, False, "none"),
        TickPoseRow(45, 53, "idle",            "down",               -24.0, 0.0,  78.0,  0.0, True,  False, None,                         (0.0,  0.0), True, False, "none"),
    ),
)

BACKBREAKER_SPEC = PairedMoveSpec(
    move_id="BACKBREAKER",
    input_btn="B",
    end_tick=65,
    primary_impact_tick=34,
    secondary_landing_tick=49,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (14, "lift"), (34, "slam_heavy"), (49, "mat")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",      "grapple_lock",        -30.0, 0.0,  30.0,  0.0, True,  False, None,                        (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "scoop_crouch",      "grapple_headlock_vic",-20.0, 0.0,  20.0,  0.0, True,  False, ("upper_hand", "upper_back"),(0.0,  0.0), True, False, "waist"),
        TickPoseRow(6,  8,  "scoop_crouch",      "vic_cradled",         -16.0, 0.0,  14.0, 14.0, False, False, ("upper_hand", "mid_back"),  (0.0, -4.0), True, False, "waist"),
        TickPoseRow(9,  11, "fg_scoop_lift",     "vic_cradled",         -12.0, 0.0,  10.0, 36.0, False, False, ("chest_cradle", "mid_back"),(2.0, -4.0), True, False, "cradle"),
        TickPoseRow(12, 14, "fg_scoop_lift",     "vic_cradled",         -10.0, 0.0,   6.0, 56.0, False, False, ("chest_cradle", "mid_back"),(2.0,  0.0), True, False, "cradle"),
        TickPoseRow(15, 18, "fg_cradle_hold",    "vic_overhead_flat",    -8.0, 0.0,   6.0, 78.0, False, False, ("chest_cradle", "mid_back"),(4.0,  6.0), True, False, "cradle"),
        TickPoseRow(19, 21, "fg_bb_lunge",       "vic_overhead_flat",    -6.0, 0.0,   8.0, 68.0, False, False, ("chest_cradle", "mid_back"),(6.0,  4.0), True, False, "cradle"),
        TickPoseRow(22, 24, "fg_bb_lunge",       "vic_overhead_flat",    -6.0, 0.0,  10.0, 58.0, False, False, ("chest_cradle", "mid_back"),(8.0, -2.0), True, False, "cradle"),
        TickPoseRow(25, 27, "fg_bb_knee_ready",  "vic_overhead_flat",    -6.0, 0.0,  18.0, 52.0, False, False, ("knee_top", "lower_back"),  (0.0, 20.0), True, False, "cradle"),
        TickPoseRow(28, 30, "fg_bb_knee_ready",  "fg_vic_bb_arch",       -6.0, 0.0,  18.0, 42.0, False, False, ("knee_top", "lower_back"),  (0.0, 12.0), True, False, "cradle"),
        TickPoseRow(31, 33, "fg_bb_knee_ready",  "fg_vic_bb_arch",       -6.0, 0.0,  18.0, 34.0, False, False, ("knee_top", "lower_back"),  (0.0,  5.0), True, True,  "cradle"),
        TickPoseRow(34, 36, "fg_bb_knee_impact", "fg_vic_bb_arch",       -6.0, 0.0,  18.0, 26.0, False, False, ("knee_top", "lower_back"),  (0.0,  0.0), True, False, "cradle"),
        TickPoseRow(37, 40, "fg_bb_knee_impact", "fg_vic_bb_arch",       -6.0, 0.0,  18.0, 28.0, False, False, ("knee_top", "lower_back"),  (0.0,  2.0), True, False, "cradle"),
        TickPoseRow(41, 43, "fg_bb_release",     "fg_vic_bb_rolloff",    -8.0, 0.0,  36.0, 24.0, False, False, ("knee_top", "lower_back"),  (16.0, 0.0), True, False, "none"),
        TickPoseRow(44, 46, "fg_bb_release",     "fg_vic_bb_rolloff",   -10.0, 0.0,  50.0, 14.0, False, False, None,                        (0.0,  0.0), True, True,  "none"),
        TickPoseRow(47, 48, "fg_bb_release",     "fg_vic_bs_descend",   -12.0, 0.0,  58.0,  6.0, True,  False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(49, 51, "getup_knee",        "vic_mat_bounce",      -16.0, 0.0,  62.0,  0.0, True,  False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(52, 56, "getup_push",        "down",                -20.0, 0.0,  64.0,  0.0, True,  False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(57, 64, "getup_rise",        "down",                -24.0, 0.0,  64.0,  0.0, True,  False, None,                        (0.0,  0.0), True, False, "none"),
    ),
)

DDT_SPEC = PairedMoveSpec(
    move_id="DDT",
    input_btn="X",
    end_tick=67,
    primary_impact_tick=31,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (18, "whiff"), (31, "slam_heavy"), (46, "mat")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",  "grapple_lock",          -30.0, 0.0,  30.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "facelock",      "vic_facelocked",        -24.0, 0.0,  24.0,  0.0, True, False, ("facelock_arm", "head"),    (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(6,  8,  "facelock",      "vic_facelocked",        -24.0, 0.0,  22.0,  0.0, True, False, ("facelock_arm", "head"),    (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(9,  12, "facelock",      "vic_facelocked",        -24.0, 0.0,  22.0,  0.0, True, False, ("facelock_arm", "head"),    (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(13, 15, "fg_ddt_lean",   "fg_vic_ddt_pitch",      -26.0, 0.0,  20.0,  0.0, True, False, ("facelock_arm", "head"),    (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(16, 18, "fg_ddt_lean",   "fg_vic_ddt_pitch",      -30.0, 0.0,  22.0,  6.0, True, False, ("facelock_arm", "head"),    (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(19, 21, "fg_ddt_fall",   "fg_vic_ddt_pitch",      -36.0,  6.0, 26.0, 14.0, True, False, ("facelock_arm", "head"),    (2.0,  0.0), True, True,  "facelock"),
        TickPoseRow(22, 24, "fg_ddt_fall",   "fg_vic_ddt_spike",      -42.0,  6.0, 32.0, 18.0, True, False, ("facelock_arm", "head"),    (4.0,  0.0), True, True,  "facelock"),
        TickPoseRow(25, 27, "fg_ddt_fall",   "fg_vic_ddt_spike",      -46.0,  2.0, 36.0,  8.0, True, False, ("facelock_arm", "head"),    (4.0, -4.0), True, True,  "facelock"),
        TickPoseRow(28, 30, "fg_ddt_land",   "fg_vic_ddt_spike",      -50.0,  0.0, 36.0,  3.0, True, False, None,                        (0.0,  0.0), True, True,  "facelock"),
        TickPoseRow(31, 33, "fg_ddt_land",   "fg_vic_ddt_spike",      -52.0,  0.0, 38.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(34, 36, "down",          "fg_vic_ddt_prone_roll", -58.0,  0.0, 48.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(37, 40, "getup_elbow",   "fg_vic_ddt_prone_roll", -60.0,  0.0, 54.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(41, 44, "getup_elbow",   "fg_vic_ddt_prone_roll", -60.0,  0.0, 58.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(45, 48, "getup_knee",    "vic_mat_bounce",        -60.0,  0.0, 60.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(49, 53, "getup_knee",    "down",                  -58.0,  0.0, 60.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(54, 59, "getup_push",    "down",                  -56.0,  0.0, 60.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
        TickPoseRow(60, 66, "getup_rise",    "down",                  -52.0,  0.0, 60.0,  0.0, True, False, None,                        (0.0,  0.0), True, False, "none"),
    ),
)

IRISH_WHIP_SPEC = PairedMoveSpec(
    move_id="IRISH WHIP",
    input_btn="Y",
    end_tick=26,
    primary_impact_tick=None,
    secondary_landing_tick=None,
    defender_release_tick=18,
    attacker_end_state="idle",
    defender_end_state="rope_run",
    sfx_ticks=((3, "grab"), (14, "whiff")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",  "grapple_lock",    -30.0, 0.0, 30.0, 0.0, True,  False, None,               (0.0, 0.0), True,  False, "collar"),
        TickPoseRow(3,  5,  "fg_whip_wrist", "grapple_lock",    -26.0, 0.0, 22.0, 0.0, True,  False, ("wrist", "wrist"), (0.0, 0.0), True,  False, "wrist"),
        TickPoseRow(6,  8,  "whip_pull",     "fg_vic_whip_turn",-28.0, 0.0, 14.0, 0.0, True,  True,  ("wrist", "wrist"), (2.0, 0.0), True,  False, "wrist"),
        TickPoseRow(9,  11, "whip_pull",     "fg_vic_whip_turn",-18.0, 0.0, 28.0, 0.0, False, True,  ("wrist", "wrist"), (4.0, 0.0), True,  False, "wrist"),
        TickPoseRow(12, 14, "whip_hurl",     "fg_vic_whip_turn", -8.0, 0.0, 52.0, 0.0, True,  True,  ("wrist", "wrist"), (8.0, 0.0), True,  True,  "wrist"),
        TickPoseRow(15, 17, "whip_hurl",     "fg_vic_whip_turn", -4.0, 0.0, 74.0, 0.0, True,  True,  None,               (0.0, 0.0), True,  True,  "none"),
        TickPoseRow(18, 20, "whip_hurl",     "run",              -6.0, 0.0, 96.0, 0.0, True,  True,  None,               (0.0, 0.0), False, False, "none"),
        TickPoseRow(21, 23, "grapple_reach", "run",             -12.0, 0.0, 96.0, 0.0, True,  True,  None,               (0.0, 0.0), False, False, "none"),
        TickPoseRow(24, 25, "idle",          "run",             -16.0, 0.0, 96.0, 0.0, True,  True,  None,               (0.0, 0.0), False, False, "none"),
    ),
)


# =============================================================================
#  TIER-2 MEDIUM-DAMAGE 60 Hz TICK TABLES (1:1 WITH medium_damage_grapple_spec.md §§ 4–6)
# =============================================================================

# A (Medium) — VERTICAL SUPLEX (66 ticks / 1.10s, primary impact tick 34)
# Classic front-facelock lift -> brief fully inverted apex -> controlled backward slam -> roll/kneel/rise!
VERTICAL_SUPLEX_SPEC = PairedMoveSpec(
    move_id="VERTICAL SUPLEX",
    input_btn="A",
    end_tick=66,
    primary_impact_tick=34,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (12, "lift"), (34, "slam_heavy"), (37, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",    "grapple_lock",        -30.0, 0.0,  30.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "facelock",        "vic_facelocked",      -24.0, 0.0,  24.0,  0.0, True,  False, ("facelock_arm", "head"),      (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(6,  8,  "mg_sup_crouch",   "vic_facelocked",      -22.0, 0.0,  20.0,  0.0, True,  False, ("facelock_arm", "head"),      (0.0,  0.0), True, False, "facelock"),
        TickPoseRow(9,  11, "mg_sup_lift_mid", "mg_vic_sup_toeoff",   -16.0, 0.0,  16.0, 18.0, True,  False, None,                          (0.0,  0.0), True, False, "waist"),
        TickPoseRow(12, 14, "mg_sup_lift_mid", "mg_vic_sup_diag_up",  -12.0, 0.0,  12.0, 44.0, True,  False, None,                          (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(15, 17, "mg_sup_apex",     "mg_vic_sup_near_inv",  -8.0, 0.0,   4.0, 68.0, True,  False, ("facelock_arm", "upper_back"),(2.0, -14.0), True, False, "shoulder"),
        TickPoseRow(18, 21, "mg_sup_apex",     "mg_vic_sup_inverted",  -8.0, 0.0,  -4.0, 76.0, True,  False, ("facelock_arm", "upper_back"),(0.0, -12.0), True, False, "shoulder"),
        TickPoseRow(22, 24, "mg_sup_fall_1",   "mg_vic_sup_desc_1",   -14.0, 0.0, -24.0, 66.0, False, False, None,                          (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(25, 27, "mg_sup_fall_2",   "mg_vic_sup_desc_2",   -24.0, 6.0, -48.0, 48.0, False, False, None,                          (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(28, 30, "mg_sup_fall_3",   "mg_vic_sup_desc_2",   -34.0, 4.0, -68.0, 26.0, False, False, None,                          (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(31, 33, "mg_sup_fall_3",   "mg_vic_sup_desc_3",   -42.0, 0.0, -82.0,  9.0, False, False, None,                          (0.0,  0.0), True, True,  "facelock"),
        TickPoseRow(34, 35, "mg_sup_impact",   "vic_mat_bounce",      -40.0, 0.0, -94.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(36, 39, "mg_sup_impact",   "vic_mat_bounce",      -36.0, 0.0, -98.0, 12.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(40, 44, "mg_sup_roll",     "down",                -24.0, 0.0,-102.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(45, 49, "getup_knee",      "down",                 -8.0, 0.0,-102.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(50, 55, "getup_push",      "down",                  4.0, 0.0,-102.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(56, 65, "getup_rise",      "down",                 12.0, 0.0,-102.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
    ),
)

# B (Medium) — PILEDRIVER (72 ticks / 1.20s, primary seated impact tick 36, rollover mat settle tick 49 [0 dmg])
# Classic front-facing seated piledriver, visibly distinct from Vertical Suplex!
PILEDRIVER_SPEC = PairedMoveSpec(
    move_id="PILEDRIVER",
    input_btn="B",
    end_tick=72,
    primary_impact_tick=36,
    secondary_landing_tick=49,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (14, "lift"), (36, "slam_heavy"), (49, "mat")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",      "grapple_lock",       -30.0,  0.0, 30.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "facelock",          "vic_facelocked",     -24.0,  0.0, 22.0,  0.0, True,  False, ("facelock_arm", "head"),      (0.0,  0.0), True, False, "waist"),
        TickPoseRow(6,  9,  "mg_pd_wide_crouch", "mg_vic_pd_folded",   -20.0,  0.0, 20.0,  0.0, True,  False, ("upper_hand", "waist"),       (0.0,  0.0), True, False, "waist"),
        TickPoseRow(10, 12, "mg_pd_wide_crouch", "mg_vic_pd_toeoff",   -18.0,  0.0, 16.0, 14.0, True,  False, None,                          (0.0,  0.0), True, False, "waist"),
        TickPoseRow(13, 15, "mg_pd_lift_mid",    "mg_vic_pd_toeoff",   -16.0,  0.0, 14.0, 28.0, True,  False, None,                          (0.0,  0.0), True, False, "waist"),
        TickPoseRow(16, 18, "mg_pd_lift_mid",    "mg_vic_pd_diag_inv", -14.0,  0.0, 12.0, 44.0, True,  False, None,                          (0.0,  0.0), True, False, "cradle"),
        TickPoseRow(19, 22, "mg_pd_apex_hold",   "mg_vic_pd_inverted", -12.0,  0.0, 10.0, 48.0, False, True,  ("chest_cradle", "waist"),     (4.0,  8.0), True, False, "cradle"),
        TickPoseRow(23, 26, "mg_pd_apex_hold",   "mg_vic_pd_inverted", -12.0,  0.0, 10.0, 50.0, False, True,  ("chest_cradle", "waist"),     (4.0, 10.0), True, False, "cradle"),
        TickPoseRow(27, 29, "mg_pd_drop_1",      "mg_vic_pd_inverted", -12.0,  4.0, 10.0, 44.0, False, True,  ("chest_cradle", "waist"),     (4.0,  6.0), True, False, "cradle"),
        TickPoseRow(30, 32, "mg_pd_drop_2",      "mg_vic_pd_drop",     -14.0, 10.0, 10.0, 34.0, False, True,  ("thigh_pocket", "crown"),     (0.0,  8.0), True, True,  "cradle"),
        TickPoseRow(33, 35, "mg_pd_drop_3",      "mg_vic_pd_drop",     -14.0,  4.0, 10.0, 20.0, False, True,  ("thigh_pocket", "crown"),     (0.0,  4.0), True, True,  "cradle"),
        TickPoseRow(36, 37, "mg_pd_sit_impact",  "mg_vic_pd_impact",   -16.0,  0.0, 10.0,  8.0, False, True,  ("thigh_pocket", "crown"),     (0.0,  0.0), True, False, "cradle"),
        TickPoseRow(38, 40, "mg_pd_sit_release", "mg_vic_pd_tip_away", -20.0,  0.0, 24.0,  6.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(41, 44, "mg_pd_sit_release", "mg_vic_pd_roll_out", -26.0,  0.0, 40.0,  4.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(45, 48, "mg_pd_turn_hand",   "mg_vic_pd_back_roll",-34.0,  0.0, 56.0,  0.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(49, 53, "getup_knee",        "down",               -42.0,  0.0, 66.0,  0.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(54, 59, "getup_push",        "down",               -46.0,  0.0, 68.0,  0.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(60, 71, "getup_rise",        "down",               -50.0,  0.0, 68.0,  0.0, True,  True,  None,                          (0.0,  0.0), True, False, "none"),
    ),
)

# X / provisional C (Medium) — GRAPPLE HEADBUTT (30 ticks / 0.50s, contact tick 11, standing stagger!)
HEADBUTT_SPEC = PairedMoveSpec(
    move_id="HEADBUTT",
    input_btn="X",
    end_tick=30,
    primary_impact_tick=11,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="hit",
    sfx_ticks=((4, "grab"), (11, "punch_3")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",  "grapple_lock",        -30.0, 0.0, 30.0, 0.0, True, False, None,                             (0.0, 0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "mg_hb_grip",    "mg_vic_hb_held",      -28.0, 0.0, 28.0, 0.0, True, False, ("upper_hand", "shoulder_grip"),  (0.0, 0.0), True, False, "collar"),
        TickPoseRow(6,  8,  "mg_hb_cock",    "mg_vic_hb_held",      -28.0, 0.0, 28.0, 0.0, True, False, ("upper_hand", "shoulder_grip"),  (2.0, 0.0), True, False, "collar"),
        TickPoseRow(9,  10, "mg_hb_lunge",   "mg_vic_hb_held",      -26.0, 0.0, 24.0, 0.0, True, False, ("forehead", "forehead"),         (8.0, 0.0), True, False, "collar"),
        TickPoseRow(11, 12, "mg_hb_contact", "mg_vic_hb_impact",    -26.0, 0.0, 22.0, 0.0, True, False, ("forehead", "forehead"),        (-8.0, 0.0), True, False, "collar"),
        TickPoseRow(13, 15, "mg_hb_recoil",  "mg_vic_hb_stagger_1", -28.0, 0.0, 42.0, 0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(16, 19, "mg_hb_recoil",  "mg_vic_hb_stagger_1", -28.0, 0.0, 56.0, 0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(20, 23, "grapple_lock",  "mg_vic_hb_stagger_2", -28.0, 0.0, 68.0, 0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(24, 29, "idle",          "mg_vic_hb_stagger_2", -28.0, 0.0, 74.0, 0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
    ),
)

# =============================================================================
#  TIER-3 HIGH-DAMAGE 60 Hz TICK TABLES (1:1 WITH high_damage_grapple_spec.md §§ 4–6)
# =============================================================================

# A (High) — STANDING RELEASE POWERBOMB (78 ticks / 1.30s, primary impact tick 48, NO sit-out, NO pin!)
POWERBOMB_SPEC = PairedMoveSpec(
    move_id="POWERBOMB",
    input_btn="A",
    end_tick=78,
    primary_impact_tick=48,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (14, "lift"), (34, "whiff"), (48, "slam_heavy"), (51, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",        "grapple_lock",          -30.0, 0.0, 30.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "hg_pb_prep",          "vic_facelocked",        -24.0, 0.0, 22.0,  0.0, True,  False, ("upper_hand", "waist"),       (0.0,  0.0), True, False, "waist"),
        TickPoseRow(6,  8,  "hg_pb_prep",          "mg_vic_pd_folded",      -22.0, 0.0, 20.0,  0.0, True,  False, ("upper_hand", "waist"),       (0.0,  0.0), True, False, "waist"),
        TickPoseRow(9,  11, "hg_pb_crouch_deep",   "mg_vic_pd_toeoff",      -20.0, 0.0, 18.0, 12.0, True,  False, None,                          (0.0,  0.0), True, False, "waist"),
        TickPoseRow(12, 14, "hg_pb_lift_rise",     "hg_vic_pb_curl",        -18.0, 0.0, 14.0, 30.0, True,  False, None,                          (0.0,  0.0), True, False, "waist"),
        TickPoseRow(15, 17, "hg_pb_lift_rise",     "hg_vic_pb_inv_lift",    -14.0, 0.0, 10.0, 56.0, True,  False, None,                          (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(18, 20, "hg_pb_hoist_hi",      "hg_vic_pb_rot_up",      -12.0, 0.0,  4.0, 82.0, False, False, None,                          (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(21, 23, "hg_pb_apex_stand",    "hg_vic_pb_seated_apex", -12.0, 0.0,  0.0, 94.0, False, False, ("shoulder_seat", "seat_hips"),(0.0, -4.0), True, False, "overhead"),
        TickPoseRow(24, 27, "hg_pb_apex_stand",    "hg_vic_pb_seated_apex", -12.0, 0.0,  0.0, 96.0, False, False, ("shoulder_seat", "seat_hips"),(0.0, -2.0), True, False, "overhead"),
        TickPoseRow(28, 30, "hg_pb_drive_1",       "hg_vic_pb_tilt_back",   -10.0, 0.0, 18.0, 86.0, False, False, None,                          (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(31, 33, "hg_pb_drive_1",       "hg_vic_pb_desc_1",       -8.0, 0.0, 34.0, 68.0, False, False, None,                          (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(34, 36, "hg_pb_drive_1",       "hg_vic_pb_desc_1",       -6.0, 0.0, 48.0, 50.0, True,  False, None,                          (0.0,  0.0), True, True,  "waist"),
        TickPoseRow(37, 39, "hg_pb_drive_2",       "hg_vic_pb_desc_2",       -4.0, 0.0, 60.0, 34.0, True,  False, None,                          (0.0,  0.0), True, True,  "waist"),
        TickPoseRow(40, 42, "hg_pb_drive_2",       "hg_vic_pb_desc_2",       -4.0, 0.0, 68.0, 20.0, True,  False, None,                          (0.0,  0.0), True, True,  "none"),
        TickPoseRow(43, 45, "hg_pb_drive_2",       "hg_vic_pb_pre_imp",      -4.0, 0.0, 74.0, 10.0, True,  False, None,                          (0.0,  0.0), True, True,  "none"),
        TickPoseRow(46, 47, "hg_pb_release",       "hg_vic_pb_pre_imp",      -6.0, 0.0, 78.0,  4.0, True,  False, None,                          (0.0,  0.0), True, True,  "none"),
        TickPoseRow(48, 49, "hg_pb_impact_recoil", "hg_vic_pb_impact",       -8.0, 0.0, 80.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(50, 52, "hg_pb_impact_recoil", "vic_mat_bounce",        -10.0, 0.0, 84.0, 10.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(53, 56, "hg_pb_impact_recoil", "down",                  -16.0, 0.0, 88.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(57, 62, "grapple_lock",        "down",                  -24.0, 0.0, 88.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(63, 69, "idle",                "down",                  -28.0, 0.0, 88.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
        TickPoseRow(70, 77, "idle",                "down",                  -30.0, 0.0, 88.0,  0.0, True,  False, None,                          (0.0,  0.0), True, False, "none"),
    ),
)

# B (High) — ROTATING SPINEBUSTER (66 ticks / 1.10s, primary impact tick 39, explosive short lift + pivot!)
SPINEBUSTER_SPEC = PairedMoveSpec(
    move_id="SPINEBUSTER",
    input_btn="B",
    end_tick=66,
    primary_impact_tick=39,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (10, "lift"), (22, "whiff"), (39, "slam_heavy"), (42, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",     "grapple_lock",      -30.0, 0.0, 30.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "collar",  0.0,  0.0),
        TickPoseRow(3,  5,  "hg_sb_squat",      "grapple_lock",      -22.0, 0.0, 22.0,  0.0, True,  False, ("upper_hand", "waist"),   (0.0, 0.0), True, False, "waist",   0.0,  0.0),
        TickPoseRow(6,  8,  "hg_sb_squat",      "vic_facelocked",    -18.0, 0.0, 18.0,  0.0, True,  False, ("upper_hand", "waist"),   (0.0, 0.0), True, False, "waist",   0.0,  0.0),
        TickPoseRow(9,  11, "hg_sb_carry",      "hg_vic_sb_air",     -14.0, 0.0, 16.0, 22.0, False, False, None,                      (0.0, 0.0), True, False, "cradle",  2.0, -2.0),
        TickPoseRow(12, 14, "hg_sb_carry",      "hg_vic_sb_air",     -10.0, 0.0, 18.0, 34.0, False, False, None,                      (0.0, 0.0), True, False, "cradle",  4.0, -4.0),
        TickPoseRow(15, 17, "hg_sb_pivot_1",    "hg_vic_sb_turn_1",   -6.0, 0.0, 20.0, 34.0, False, False, None,                      (0.0, 0.0), True, False, "cradle",  8.0, -8.0),
        TickPoseRow(18, 20, "hg_sb_turn_34",    "hg_vic_sb_turn_1",   -2.0, 0.0, 24.0, 36.0, True,  False, None,                      (0.0, 0.0), True, True,  "cradle", 10.0, -6.0),
        TickPoseRow(21, 23, "hg_sb_turn_34",    "hg_vic_sb_turn_2",    4.0, 0.0, 34.0, 34.0, True,  False, None,                      (0.0, 0.0), True, True,  "cradle",  8.0, -2.0),
        TickPoseRow(24, 26, "hg_sb_drive_low",  "hg_vic_sb_turn_2",    8.0, 0.0, 46.0, 28.0, True,  False, None,                      (0.0, 0.0), True, True,  "waist",   4.0,  2.0),
        TickPoseRow(27, 29, "hg_sb_drive_low",  "hg_vic_sb_desc",     10.0, 0.0, 56.0, 22.0, True,  False, None,                      (0.0, 0.0), True, True,  "waist",   2.0,  2.0),
        TickPoseRow(30, 32, "hg_sb_drive_low",  "hg_vic_sb_desc",     12.0, 0.0, 64.0, 15.0, True,  False, None,                      (0.0, 0.0), True, True,  "waist",   0.0,  0.0),
        TickPoseRow(33, 35, "hg_sb_drive_low",  "hg_vic_sb_desc",     12.0, 0.0, 72.0,  9.0, True,  False, None,                      (0.0, 0.0), True, True,  "none",    0.0,  0.0),
        TickPoseRow(36, 38, "hg_sb_impact_low", "hg_vic_sb_pre_imp",  12.0, 0.0, 76.0,  4.0, True,  False, None,                      (0.0, 0.0), True, True,  "none",    0.0,  0.0),
        TickPoseRow(39, 40, "hg_sb_impact_low", "hg_vic_sb_impact",   10.0, 0.0, 78.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
        TickPoseRow(41, 43, "hg_sb_impact_low", "vic_mat_bounce",      6.0, 0.0, 82.0,  9.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
        TickPoseRow(44, 47, "hg_sb_withdraw",   "down",               -2.0, 0.0, 86.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
        TickPoseRow(48, 52, "hg_sb_withdraw",   "down",              -10.0, 0.0, 86.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
        TickPoseRow(53, 58, "grapple_lock",     "down",              -18.0, 0.0, 86.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
        TickPoseRow(59, 65, "idle",             "down",              -22.0, 0.0, 86.0,  0.0, True,  False, None,                      (0.0, 0.0), True, False, "none",    0.0,  0.0),
    ),
)

# X (High) — SWINGING NECKBREAKER (60 ticks / 1.00s, primary impact tick 32, fast low-elevation rotational snap!)
SWINGING_NECKBREAKER_SPEC = PairedMoveSpec(
    move_id="SWINGING NECKBREAKER",
    input_btn="X",
    end_tick=60,
    primary_impact_tick=32,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (15, "whiff"), (32, "slam_heavy"), (35, "mat")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",      "grapple_lock",        -30.0, 0.0, 30.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "collar",   0.0,  0.0),
        TickPoseRow(3,  5,  "hg_nb_hold",        "mg_vic_hb_held",      -24.0, 0.0, 24.0,  0.0, True,  False, ("neck_hold", "head"),      (0.0, 0.0), True, False, "facelock", 0.0,  0.0),
        TickPoseRow(6,  8,  "hg_nb_pivot",       "hg_vic_nb_turn_1",    -20.0, 0.0, 20.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "facelock",-4.0,  4.0),
        TickPoseRow(9,  11, "hg_nb_pivot",       "hg_vic_nb_turn_1",    -14.0, 0.0, 14.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "facelock",-8.0,  8.0),
        TickPoseRow(12, 14, "hg_nb_swing_turn",  "hg_vic_nb_turn_2",    -10.0, 0.0, 10.0,  0.0, False, False, None,                       (0.0, 0.0), True, False, "facelock",-6.0,  8.0),
        TickPoseRow(15, 17, "hg_nb_swing_turn",  "hg_vic_nb_turn_2",    -16.0, 0.0, 18.0,  4.0, False, False, None,                       (0.0, 0.0), True, False, "facelock",-2.0,  6.0),
        TickPoseRow(18, 20, "hg_nb_fall_diag",   "hg_vic_nb_turn_2",    -24.0, 4.0, 26.0,  8.0, False, False, None,                       (0.0, 0.0), True, True,  "facelock", 0.0,  4.0),
        TickPoseRow(21, 23, "hg_nb_fall_diag",   "hg_vic_nb_fall_diag", -32.0, 8.0, 34.0, 14.0, True,  False, None,                       (0.0, 0.0), True, True,  "facelock", 0.0,  2.0),
        TickPoseRow(24, 26, "hg_nb_fall_diag",   "hg_vic_nb_fall_diag", -40.0, 6.0, 42.0, 12.0, True,  False, None,                       (0.0, 0.0), True, True,  "facelock", 0.0,  0.0),
        TickPoseRow(27, 29, "hg_nb_fall_diag",   "hg_vic_nb_fall_diag", -46.0, 2.0, 48.0,  7.0, True,  False, None,                       (0.0, 0.0), True, True,  "facelock", 0.0,  0.0),
        TickPoseRow(30, 31, "hg_nb_land_side",   "hg_vic_nb_pre_imp",   -50.0, 0.0, 52.0,  3.0, True,  False, None,                       (0.0, 0.0), True, True,  "none",     0.0,  0.0),
        TickPoseRow(32, 33, "hg_nb_land_side",   "hg_vic_nb_impact",    -52.0, 0.0, 56.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(34, 36, "hg_nb_land_side",   "vic_mat_bounce",      -54.0, 0.0, 62.0,  8.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(37, 40, "hg_nb_roll_recover","down",                -56.0, 0.0, 66.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(41, 44, "getup_knee",        "down",                -56.0, 0.0, 66.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(45, 49, "getup_push",        "down",                -52.0, 0.0, 66.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(50, 54, "getup_rise",        "down",                -48.0, 0.0, 66.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(55, 59, "idle",              "down",                -46.0, 0.0, 66.0,  0.0, True,  False, None,                       (0.0, 0.0), True, False, "none",     0.0,  0.0),
    ),
)

# =============================================================================
#  TIER-4 CRITICAL-DAMAGE 60 Hz FINISHER TIMELINES (1:1 WITH critical_damage_finisher_spec.md §§ 4–6)
# =============================================================================

# A (Critical) — RAZOR'S EDGE (96 ticks / 1.60s, impact tick 67, iconic wide-arm upright crucifix, standing finish!)
RAZORS_EDGE_SPEC = PairedMoveSpec(
    move_id="RAZOR'S EDGE",
    input_btn="A",
    end_tick=96,
    primary_impact_tick=67,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (14, "lift"), (28, "crowd_pop_light"), (46, "whiff"), (67, "slam_finisher"), (71, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",        "grapple_lock",             -30.0, 0.0,  30.0,  0.0, True,  False, None,                               (0.0,  0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "cg_re_prep",          "vic_facelocked",           -24.0, 0.0,  22.0,  0.0, True,  False, ("upper_hand", "waist"),            (0.0,  0.0), True, False, "waist"),
        TickPoseRow(6,  8,  "cg_re_prep",          "cg_vic_re_fold",           -22.0, 0.0,  20.0,  0.0, True,  False, ("upper_hand", "waist"),            (0.0,  0.0), True, False, "waist"),
        TickPoseRow(9,  11, "cg_re_crouch_deep",   "mg_vic_pd_toeoff",         -20.0, 0.0,  16.0, 12.0, True,  False, None,                               (0.0,  0.0), True, False, "waist"),
        TickPoseRow(12, 14, "cg_re_lift_rise",     "hg_vic_pb_curl",           -18.0, 0.0,  12.0, 32.0, True,  False, None,                               (0.0,  0.0), True, False, "waist"),
        TickPoseRow(15, 17, "cg_re_lift_rise",     "cg_vic_re_inv_lift",       -16.0, 0.0,   6.0, 56.0, True,  False, None,                               (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(18, 20, "cg_re_hoist_hi",      "cg_vic_re_rot_up",         -14.0, 0.0,  -4.0, 72.0, False, False, None,                               (0.0,  0.0), True, False, "shoulder"),
        TickPoseRow(21, 23, "cg_re_hoist_hi",      "cg_vic_re_arms_open",      -12.0, 0.0, -14.0, 62.0, True,  True,  ("crucifix_grip", "crucifix_under"),(-2.0, -4.0), True, False, "overhead"),
        TickPoseRow(24, 26, "cg_re_crucifix_hold", "cg_vic_re_arms_open",      -12.0, 0.0, -16.0, 66.0, True,  True,  ("crucifix_grip", "crucifix_under"),(-2.0, -2.0), True, False, "overhead"),
        TickPoseRow(27, 29, "cg_re_crucifix_hold", "cg_vic_re_crucifix_hold",  -12.0, 0.0, -16.0, 70.0, True,  True,  ("crucifix_grip", "crucifix_under"),(-2.0,  0.0), True, False, "overhead"),
        TickPoseRow(30, 33, "cg_re_crucifix_flex", "cg_vic_re_crucifix_settle",-12.0, 0.0, -16.0, 64.0, True,  True,  ("crucifix_grip", "crucifix_under"),(-2.0, -4.0), True, False, "overhead"),
        TickPoseRow(34, 37, "cg_re_crucifix_hold", "cg_vic_re_crucifix_hold",  -12.0, 0.0, -16.0, 70.0, True,  True,  ("crucifix_grip", "crucifix_under"),(-2.0,  0.0), True, False, "overhead"),
        TickPoseRow(38, 40, "cg_re_hoist_hi",      "cg_vic_re_tilt_release",   -10.0, 0.0,   4.0, 72.0, False, False, None,                               (0.0,  0.0), True, False, "overhead"),
        TickPoseRow(41, 43, "cg_re_release_drive", "cg_vic_re_tilt_release",    -8.0, 0.0,  20.0, 68.0, False, False, None,                               (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(44, 46, "cg_re_release_drive", "cg_vic_re_desc_1",          -6.0, 0.0,  36.0, 58.0, False, False, None,                               (0.0,  0.0), True, True,  "shoulder"),
        TickPoseRow(47, 49, "cg_re_release_drive", "cg_vic_re_desc_1",          -4.0, 0.0,  50.0, 44.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(50, 52, "cg_re_release_drive", "cg_vic_re_desc_1",          -4.0, 0.0,  62.0, 32.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(53, 55, "cg_re_release_drive", "cg_vic_re_pre_imp",         -4.0, 0.0,  72.0, 22.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(56, 58, "cg_re_impact_recoil", "cg_vic_re_pre_imp",         -6.0, 0.0,  78.0, 14.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(59, 61, "cg_re_impact_recoil", "cg_vic_re_pre_imp",         -6.0, 0.0,  82.0,  8.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(62, 66, "cg_re_impact_recoil", "cg_vic_re_pre_imp",         -8.0, 0.0,  86.0,  3.0, True,  False, None,                               (0.0,  0.0), True, True,  "none"),
        TickPoseRow(67, 70, "cg_re_impact_recoil", "cg_vic_re_impact",          -8.0, 0.0,  88.0,  0.0, True,  False, None,                               (0.0,  0.0), True, False, "none"),
        TickPoseRow(71, 74, "cg_re_prep",          "vic_mat_bounce",           -14.0, 0.0,  90.0, 11.0, True,  False, None,                               (0.0,  0.0), True, False, "none"),
        TickPoseRow(75, 79, "grapple_lock",        "down",                     -20.0, 0.0,  90.0,  0.0, True,  False, None,                               (0.0,  0.0), True, False, "none"),
        TickPoseRow(80, 87, "grapple_lock",        "down",                     -26.0, 0.0,  90.0,  0.0, True,  False, None,                               (0.0,  0.0), True, False, "none"),
        TickPoseRow(88, 95, "idle",                "down",                     -30.0, 0.0,  90.0,  0.0, True,  False, None,                               (0.0,  0.0), True, False, "none"),
    ),
)

# B (Critical) — SPEAR (60 ticks / 1.00s, visual torso hit tick 12, mat impact tick 32, short-range explosive tackle!)
SPEAR_SPEC = PairedMoveSpec(
    move_id="SPEAR",
    input_btn="B",
    end_tick=60,
    primary_impact_tick=32,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((3, "grab"), (9, "whiff"), (12, "shoulder_bump"), (32, "slam_finisher"), (35, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",        "grapple_lock",       -30.0,  0.0, 30.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "collar"),
        TickPoseRow(3,  5,  "cg_sp_crouch",        "cg_vic_sp_exposed",  -44.0,  0.0, 34.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(6,  8,  "cg_sp_coil",          "cg_vic_sp_exposed",  -50.0,  0.0, 36.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(9,  11, "cg_sp_burst_1",       "cg_vic_sp_react",    -20.0,  0.0, 36.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(12, 14, "cg_sp_contact_drive", "cg_vic_sp_fold_back",  4.0,  4.0, 36.0,  0.0, True, False, ("spear_shoulder", "midsection"), (-6.0, 0.0), True, True,  "waist"),
        TickPoseRow(15, 17, "cg_sp_contact_drive", "cg_vic_sp_lifted",    20.0,  8.0, 48.0, 14.0, True, False, None,                             (0.0, 0.0), True, True,  "waist"),
        TickPoseRow(18, 20, "cg_sp_fall_horiz",    "cg_vic_sp_lifted",    32.0, 10.0, 60.0, 22.0, True, False, None,                             (0.0, 0.0), True, True,  "waist"),
        TickPoseRow(21, 23, "cg_sp_fall_horiz",    "cg_vic_sp_air_back",  44.0, 10.0, 70.0, 24.0, True, False, None,                             (0.0, 0.0), True, True,  "waist"),
        TickPoseRow(24, 26, "cg_sp_fall_horiz",    "cg_vic_sp_air_back",  52.0,  6.0, 78.0, 16.0, True, False, None,                             (0.0, 0.0), True, True,  "waist"),
        TickPoseRow(27, 29, "cg_sp_impact_low",    "cg_vic_sp_pre_imp",   56.0,  2.0, 84.0,  8.0, True, False, None,                             (0.0, 0.0), True, True,  "none"),
        TickPoseRow(30, 31, "cg_sp_impact_low",    "cg_vic_sp_pre_imp",   58.0,  0.0, 86.0,  3.0, True, False, None,                             (0.0, 0.0), True, True,  "none"),
        TickPoseRow(32, 32, "cg_sp_impact_low",    "cg_vic_sp_impact",    58.0,  0.0, 86.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(33, 35, "cg_sp_impact_low",    "vic_mat_bounce",      54.0,  0.0, 88.0, 10.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(36, 39, "cg_sp_kneel_sep",     "down",                26.0,  0.0, 88.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(40, 43, "getup_knee",          "down",                16.0,  0.0, 88.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(44, 49, "getup_push",          "down",                12.0,  0.0, 88.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(50, 55, "getup_rise",          "down",                10.0,  0.0, 88.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
        TickPoseRow(56, 59, "idle",                "down",                 8.0,  0.0, 88.0,  0.0, True, False, None,                             (0.0, 0.0), True, False, "none"),
    ),
)

# X (Critical) — F5 (90 ticks / 1.50s, impact tick 62, horizontal fireman's carry -> rotational release -> FACE-DOWN PRONE!)
F5_SPEC = PairedMoveSpec(
    move_id="F5",
    input_btn="X",
    end_tick=90,
    primary_impact_tick=62,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down_prone",
    sfx_ticks=((4, "grab"), (12, "lift"), (24, "crowd_pop_light"), (36, "whiff"), (62, "slam_finisher"), (66, "mat")),
    poses=(
        TickPoseRow(0,  2,  "grapple_lock",      "grapple_lock",          -30.0, 0.0, 30.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "collar",   0.0,   0.0),
        TickPoseRow(3,  5,  "cg_f5_prep_low",    "cg_vic_f5_fold",        -22.0, 0.0, 20.0,   0.0, True,  False, ("upper_hand", "waist"),         (0.0,  0.0), True, False, "waist",    0.0,   0.0),
        TickPoseRow(6,  8,  "cg_f5_prep_low",    "cg_vic_f5_fold",        -18.0, 0.0, 16.0,   0.0, True,  False, ("upper_hand", "waist"),         (0.0,  0.0), True, False, "waist",    0.0,   0.0),
        TickPoseRow(9,  11, "cg_f5_lift_mid",    "cg_vic_f5_lift_diag",   -16.0, 0.0, 12.0,  18.0, True,  False, None,                            (0.0,  0.0), True, False, "waist",    0.0,   0.0),
        TickPoseRow(12, 14, "cg_f5_lift_mid",    "cg_vic_f5_lift_diag",   -14.0, 0.0,  8.0,  46.0, False, False, None,                            (0.0,  0.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(15, 17, "cg_f5_carry_hold",  "cg_vic_f5_lift_diag",   -12.0, 0.0,  2.0,  76.0, False, False, None,                            (0.0,  0.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(18, 20, "cg_f5_carry_hold",  "cg_vic_f5_carry_horiz", -12.0, 0.0, -8.0,  96.0, False, False, ("shoulder_carry", "belly_mid"), (0.0,  2.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(21, 23, "cg_f5_carry_hold",  "cg_vic_f5_carry_horiz", -12.0, 0.0, -8.0, 102.0, False, False, ("shoulder_carry", "belly_mid"), (0.0,  4.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(24, 27, "cg_f5_carry_settle","cg_vic_f5_carry_horiz", -12.0, 0.0, -8.0,  96.0, False, False, ("shoulder_carry", "belly_mid"), (0.0,  0.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(28, 31, "cg_f5_carry_hold",  "cg_vic_f5_carry_horiz", -12.0, 0.0, -8.0, 102.0, False, False, ("shoulder_carry", "belly_mid"), (0.0,  4.0), True, False, "shoulder", 0.0,   0.0),
        TickPoseRow(32, 34, "cg_f5_pivot_turn",  "cg_vic_f5_spin_1",       -8.0, 0.0,  6.0,  98.0, False, False, None,                            (0.0,  0.0), True, True,  "shoulder", 6.0,  -8.0),
        TickPoseRow(35, 37, "cg_f5_pivot_turn",  "cg_vic_f5_spin_1",       -4.0, 0.0, 20.0,  92.0, True,  False, None,                            (0.0,  0.0), True, True,  "shoulder",10.0, -12.0),
        TickPoseRow(38, 40, "cg_f5_spin_release","cg_vic_f5_release_diag", -2.0, 0.0, 34.0,  84.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     8.0,  -8.0),
        TickPoseRow(41, 43, "cg_f5_spin_release","cg_vic_f5_release_diag", -2.0, 0.0, 48.0,  72.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     4.0,  -4.0),
        TickPoseRow(44, 46, "cg_f5_spin_release","cg_vic_f5_desc_1",       -4.0, 0.0, 60.0,  58.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     2.0,  -2.0),
        TickPoseRow(47, 49, "cg_f5_impact_low",  "cg_vic_f5_desc_1",       -4.0, 0.0, 70.0,  44.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     0.0,   0.0),
        TickPoseRow(50, 52, "cg_f5_impact_low",  "cg_vic_f5_desc_1",       -6.0, 0.0, 78.0,  30.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     0.0,   0.0),
        TickPoseRow(53, 55, "cg_f5_impact_low",  "cg_vic_f5_pre_imp",      -6.0, 0.0, 84.0,  18.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     0.0,   0.0),
        TickPoseRow(56, 58, "cg_f5_impact_low",  "cg_vic_f5_pre_imp",      -6.0, 0.0, 88.0,   9.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     0.0,   0.0),
        TickPoseRow(59, 61, "cg_f5_impact_low",  "cg_vic_f5_pre_imp",      -6.0, 0.0, 90.0,   3.0, True,  False, None,                            (0.0,  0.0), True, True,  "none",     0.0,   0.0),
        TickPoseRow(62, 62, "cg_f5_impact_low",  "cg_vic_f5_impact",       -6.0, 0.0, 90.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
        TickPoseRow(63, 65, "cg_f5_impact_low",  "cg_vic_f5_impact",       -8.0, 0.0, 92.0,   8.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
        TickPoseRow(66, 70, "cg_f5_lift_mid",    "cg_vic_f5_prone",       -14.0, 0.0, 92.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
        TickPoseRow(71, 76, "grapple_lock",      "cg_vic_f5_prone",       -20.0, 0.0, 92.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
        TickPoseRow(77, 83, "idle",              "cg_vic_f5_prone",       -26.0, 0.0, 92.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
        TickPoseRow(84, 89, "idle",              "cg_vic_f5_prone",       -28.0, 0.0, 92.0,   0.0, True,  False, None,                            (0.0,  0.0), True, False, "none",     0.0,   0.0),
    ),
)

# =============================================================================
#  PACK 01 — BREAD-AND-BUTTER BASICS (60 Hz Synchronized Tick-Authored Specs!)
#  SNAPMARE (42t/23) | ARM DRAG (44t/24) | HIP TOSS v2 (46t/28, bounce 32)
#  Note: TickPoseRow uses (atk_f, atk_u=Lift/Z, vic_f, vic_u=Lift/Z, ..., atk_l=Depth/Y, vic_l=Depth/Y)
# =============================================================================

# Snapmare (42 ticks / 700 ms, primary mat impact tick 23; short-stun seated knockdown)
SNAPMARE_SPEC = PairedMoveSpec(
    move_id="SNAPMARE",
    input_btn="A",
    end_tick=42,
    primary_impact_tick=23,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((3, "grab"), (9, "impact_grunt"), (15, "whiff"), (23, "mat"), (28, "step_run")),
    poses=(
        TickPoseRow(0,  2,  "snapmare_grab",  "grapple_lock",     0.0, 0.0, 28.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "collar",   0.0,  0.0),
        TickPoseRow(3,  6,  "snapmare_grab",  "grapple_lock",     4.0, 0.0, 20.0,  0.0, True,  False, ("headlock_arm", "head"),   (0.0, 0.0), True, False, "collar",  -2.0, -2.0),
        TickPoseRow(7,  10, "snapmare_turn",  "vic_snap_lean",    5.0, 0.0, 15.0,  8.0, True,  False, None,                     (0.0, 0.0), True, False, "shoulder",-3.0, -2.0),
        TickPoseRow(11, 14, "snapmare_turn",  "vic_snap_lean",    6.0, 0.0, 10.0, 16.0, True,  False, None,                     (0.0, 0.0), True, False, "shoulder",-4.0, -2.0),
        TickPoseRow(15, 17, "snapmare_pull",  "vic_snap_invert",  6.0, 0.0, 26.0, 58.0, False, False, None,                     (0.0, 0.0), True, True,  "collar",  -4.0,  0.0),
        TickPoseRow(18, 20, "snapmare_pull",  "vic_snap_invert",  6.0, 0.0, 38.0, 40.0, False, False, None,                     (0.0, 0.0), True, True,  "collar",  -4.0,  0.0),
        TickPoseRow(21, 22, "snapmare_pull",  "vic_snap_invert",  6.0, 0.0, 46.0, 24.0, False, False, None,                     (0.0, 0.0), True, True,  "collar",  -4.0,  0.0),
        TickPoseRow(23, 24, "snapmare_kneel", "vic_snap_seat",    6.0, 0.0, 54.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",    -4.0,  0.0),
        TickPoseRow(25, 27, "snapmare_kneel", "vic_snap_seat",    4.0, 0.0, 56.0,  6.0, True,  False, None,                     (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(28, 31, "snapmare_ready", "vic_snap_seat",    2.0, 0.0, 57.0,  3.0, True,  False, None,                     (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(32, 35, "snapmare_ready", "vic_snap_seat",    0.0, 0.0, 58.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",     0.0,  0.0),
        TickPoseRow(36, 41, "idle",           "down",             0.0, 0.0, 58.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",     0.0,  0.0),
    ),
)

# Arm Drag (44 ticks / 733 ms, primary mat crash tick 24; agile kip-up recovery + high momentum gain)
ARM_DRAG_SPEC = PairedMoveSpec(
    move_id="ARM DRAG",
    input_btn="A",
    end_tick=44,
    primary_impact_tick=24,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (10, "step_run"), (16, "whiff"), (24, "slam"), (32, "whiff")),
    poses=(
        TickPoseRow(0,  2,  "armdrag_catch", "grapple_lock",      0.0,  0.0, 30.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "wrist",  0.0, 0.0),
        TickPoseRow(3,  6,  "armdrag_catch", "grapple_lock",      6.0,  0.0, 18.0,  0.0, True,  False, ("wrist_grip", "waist"),  (0.0, 0.0), True, False, "wrist",  4.0, 2.0),
        TickPoseRow(7,  10, "armdrag_drop",  "vic_armdrag_lift",  9.0,  0.0, 16.0, 10.0, False, False, None,                     (0.0, 0.0), True, False, "wrist",  5.0, 2.0),
        TickPoseRow(11, 15, "armdrag_drop",  "vic_armdrag_lift", 12.0,  0.0, 14.0, 22.0, False, False, None,                     (0.0, 0.0), True, False, "wrist",  6.0, 2.0),
        TickPoseRow(16, 18, "armdrag_pull",  "vic_armdrag_arc",  13.0,  0.0, 48.0, 66.0, False, False, None,                     (0.0, 0.0), True, True,  "wrist",  5.0, 0.0),
        TickPoseRow(19, 21, "armdrag_pull",  "vic_armdrag_arc",  14.0,  0.0, 64.0, 44.0, False, False, None,                     (0.0, 0.0), True, True,  "wrist",  4.0, 0.0),
        TickPoseRow(22, 23, "armdrag_pull",  "vic_armdrag_arc",  14.0,  0.0, 76.0, 22.0, False, False, None,                     (0.0, 0.0), True, True,  "wrist",  4.0, 0.0),
        TickPoseRow(24, 25, "armdrag_sit",   "vic_mat_bounce",   14.0,  0.0, 82.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   4.0, 0.0),
        TickPoseRow(26, 29, "armdrag_sit",   "vic_mat_bounce",   10.0,  0.0, 84.0, 10.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   2.0, 0.0),
        TickPoseRow(30, 33, "armdrag_kipup", "vic_armdrag_roll",  6.0, 18.0, 85.0,  4.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(34, 36, "armdrag_kipup", "vic_armdrag_roll",  4.0,  0.0, 86.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(37, 40, "idle",          "down",              2.0,  0.0, 86.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(41, 43, "idle",          "down",              0.0,  0.0, 86.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0, 0.0),
    ),
)

# Hip Toss v2 (46 ticks / 767 ms, primary impact tick 28, bounce tick 32; exact terminal Atk F=+24, Def F=-86)
HIP_TOSS_V2_SPEC = PairedMoveSpec(
    move_id="HIP TOSS",
    input_btn="A",
    end_tick=46,
    primary_impact_tick=28,
    secondary_landing_tick=32,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (13, "lift"), (16, "whiff"), (22, "dive_whoosh"), (28, "slam"), (32, "bounce")),
    poses=(
        TickPoseRow(0,  2,  "hiptoss_enter",  "grapple_lock",        0.0, 0.0,  28.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "wrist",  0.0,  0.0),
        TickPoseRow(3,  5,  "hiptoss_enter",  "grapple_lock",        8.0, 0.0,  20.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "wrist", -2.0, -2.0),
        TickPoseRow(6,  10, "hiptoss_load",   "vic_hiptoss_load",   12.0, 0.0,  16.0, 12.0, True,  False, ("hip_fulcrum", "waist"), (0.0, 0.0), True, False, "waist", -2.0, -2.0),
        TickPoseRow(11, 14, "hiptoss_load",   "vic_hiptoss_load",   16.0, 0.0,  12.0, 26.0, True,  False, None,                     (0.0, 0.0), True, False, "waist", -2.0, -2.0),
        TickPoseRow(15, 17, "hiptoss_hurl",   "vic_hiptoss_apex",   18.0, 0.0,  -8.0, 64.0, False, False, None,                     (0.0, 0.0), True, True,  "wrist", -1.0,  0.0),
        TickPoseRow(18, 20, "hiptoss_hurl",   "vic_hiptoss_apex",   20.0, 0.0, -24.0, 84.0, False, False, None,                     (0.0, 0.0), True, True,  "wrist",  0.0,  0.0),
        TickPoseRow(21, 23, "hiptoss_hurl",   "vic_hiptoss_drop",   22.0, 0.0, -52.0, 54.0, True,  False, None,                     (0.0, 0.0), True, True,  "none",   0.0,  0.0),
        TickPoseRow(24, 26, "hiptoss_hurl",   "vic_hiptoss_drop",   24.0, 0.0, -74.0, 24.0, True,  False, None,                     (0.0, 0.0), True, True,  "none",   0.0,  0.0),
        TickPoseRow(27, 27, "hiptoss_follow", "vic_hiptoss_drop",   24.0, 0.0, -79.0, 10.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0,  0.0),
        TickPoseRow(28, 31, "hiptoss_follow", "vic_hiptoss_impact", 24.0, 0.0, -82.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0,  0.0),
        TickPoseRow(32, 35, "hiptoss_reset",  "vic_mat_bounce",     24.0, 0.0, -85.0, 12.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0,  0.0),
        TickPoseRow(36, 38, "hiptoss_reset",  "vic_hiptoss_groan",  24.0, 0.0, -86.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0,  0.0),
        TickPoseRow(39, 45, "idle",           "down",               24.0, 0.0, -86.0,  0.0, True,  False, None,                     (0.0, 0.0), True, False, "none",   0.0,  0.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 01 pose key when `<id>_pack01_basics_v2.png` is absent
PACK01_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    "chop_windup": ("punch", "idle"),
    "chop_swing": ("punch_cross", "punch", "idle"),
    "chop_contact": ("haymaker", "punch_cross", "punch", "idle"),
    "chop_follow": ("punch", "idle"),
    "chop_corner_pin": ("haymaker", "punch", "idle"),
    "vic_chest_recoil": ("hit_snap", "hit", "idle"),
    "vic_chest_clutch": ("hit_stagger", "gut_hit", "hit", "idle"),
    "vic_corner_recoil": ("corner_stun", "hit_snap", "hit", "idle"),
    "lariat_prep": ("run", "punch", "idle"),
    "lariat_extend": ("clothesline", "haymaker", "punch", "idle"),
    "lariat_follow": ("clothesline", "haymaker", "punch", "idle"),
    "lariat_brake": ("rope_brace", "idle"),
    "lariat_heavy_drive": ("clothesline", "haymaker", "punch", "idle"),
    "vic_lariat_whip": ("fall", "hit_snap", "hit", "idle"),
    "vic_lariat_flip": ("fall", "vic_overhead_flat", "hit", "idle"),
    "vic_lariat_spin": ("fall", "vic_suplex_vert", "hit", "idle"),
    "snapmare_grab": ("facelock", "grapple_lock", "grapple", "idle"),
    "snapmare_turn": ("scoop_crouch", "facelock", "grapple", "idle"),
    "snapmare_pull": ("hiptoss_pivot", "whip_pull", "scoop_crouch", "grapple", "idle"),
    "snapmare_kneel": ("piledriver_sit", "scoop_crouch", "getup", "idle"),
    "snapmare_ready": ("getup_rise", "getup", "idle"),
    "vic_snap_lean": ("vic_facelocked", "grapple_headlock_vic", "gut_hit", "hit", "idle"),
    "vic_snap_invert": ("vic_cradled", "vic_suplex_vert", "fall", "hit", "idle"),
    "vic_snap_seat": ("vic_mat_bounce", "down", "getup_elbow", "hit", "idle"),
    "armdrag_catch": ("whip_pull", "grapple_lock", "grapple", "idle"),
    "armdrag_drop": ("scoop_crouch", "backdrop_duck", "grapple", "idle"),
    "armdrag_pull": ("hiptoss_hurl", "whip_hurl", "slam_drive", "down", "idle"),
    "armdrag_sit": ("getup_elbow", "piledriver_sit", "getup", "idle"),
    "armdrag_kipup": ("getup_rise", "getup_push", "getup", "idle"),
    "vic_armdrag_lift": ("vic_cradled", "hit_stagger", "hit", "idle"),
    "vic_armdrag_arc": ("vic_overhead_flat", "vic_cradled", "fall", "hit", "idle"),
    "vic_armdrag_roll": ("roll_tuck", "vic_mat_bounce", "down", "idle"),
    "hiptoss_enter": ("grapple_lock", "whip_pull", "grapple", "idle"),
    "hiptoss_load": ("hiptoss_pivot", "scoop_crouch", "grapple", "idle"),
    "hiptoss_hurl": ("hiptoss_hurl", "whip_hurl", "slam_drive", "lift", "idle"),
    "hiptoss_follow": ("slam_drive", "hiptoss_hurl", "grapple", "idle"),
    "hiptoss_reset": ("getup_rise", "idle"),
    "hiptoss_taunt_wrist": ("taunt", "idle"),
    "vic_hiptoss_load": ("vic_cradled", "hit_stagger", "hit", "idle"),
    "vic_hiptoss_apex": ("vic_suplex_vert", "vic_overhead_flat", "fall", "hit", "idle"),
    "vic_hiptoss_drop": ("vic_overhead_flat", "fall", "hit", "idle"),
    "vic_hiptoss_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    "vic_hiptoss_slide": ("down", "vic_mat_bounce", "idle"),
    "vic_hiptoss_groan": ("down", "idle"),
}

# =============================================================================
#  PACK 02 — RUNNING, REBOUND & COUNTER ATTACKS (60 Hz Synchronized Tick Specs!)
#  RUNNING BULLDOG (52t/30, down_prone) | LOU THESZ PRESS (74t/12 + punches 18/28/38)
# =============================================================================

# Running Bulldog (52 ticks / 867 ms, faceplant impact tick 30, bounce 34; defender lands PRONE!)
RUNNING_BULLDOG_SPEC = PairedMoveSpec(
    move_id="RUNNING BULLDOG",
    input_btn="X",
    end_tick=52,
    primary_impact_tick=30,
    secondary_landing_tick=34,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down_prone",
    sfx_ticks=((3, "grab"), (10, "step_run"), (16, "step_run"), (20, "whiff"), (30, "slam_heavy"), (34, "bounce"), (35, "mat")),
    poses=(
        TickPoseRow(0,  4,  "bdog_grab",        "vic_bdog_bend",      0.0,  0.0, -14.0,  0.0, True, True, None,                    (0.0, 0.0), True, False, "collar",   4.0, -4.0),
        TickPoseRow(5,  8,  "bdog_headlock_clinch", "vic_bdog_bend",  6.0,  0.0,  -8.0,  0.0, True, True, ("headlock_r", "head"),  (0.0, 0.0), True, False, "collar",   4.0, -4.0),
        TickPoseRow(9,  14, "bdog_run_1",       "vic_bdog_drag",     16.0,  0.0,   2.0,  0.0, True, True, ("headlock_r", "head"),  (0.0, 0.0), True, False, "collar",   4.0, -4.0),
        TickPoseRow(15, 19, "bdog_run_2",       "vic_bdog_drag",     32.0,  0.0,  18.0,  0.0, True, True, ("headlock_r", "head"),  (0.0, 0.0), True, False, "collar",   4.0, -4.0),
        TickPoseRow(20, 25, "bdog_leap",        "vic_bdog_air",      46.0, 38.0,  34.0, 30.0, True, True, None,                    (0.0, 0.0), True, True,  "collar",   4.0, -4.0),
        TickPoseRow(26, 29, "bdog_leap",        "vic_bdog_air",      54.0, 18.0,  44.0, 12.0, True, True, None,                    (0.0, 0.0), True, True,  "collar",   4.0, -4.0),
        TickPoseRow(30, 34, "bdog_sit_impact",  "vic_bdog_faceplant",58.0,  0.0,  50.0,  0.0, True, True, None,                    (0.0, 0.0), True, False, "none",     4.0, -4.0),
        TickPoseRow(35, 43, "getup_knee",       "vic_bdog_skid",     44.0,  0.0,  54.0,  0.0, True, True, None,                    (0.0, 0.0), True, False, "none",     2.0, -2.0),
        TickPoseRow(44, 51, "idle",             "cg_vic_f5_prone",    0.0,  0.0,  54.0,  0.0, True, True, None,                    (0.0, 0.0), True, False, "none",     0.0,  0.0),
    ),
)

# Lou Thesz Press & Mounted Punches (74 ticks / 1.23s; slam t=12 + 3 rapid mounted punches t=18, 28, 38!)
LOU_THESZ_PRESS_SPEC = PairedMoveSpec(
    move_id="LOU THESZ PRESS",
    input_btn="X",
    end_tick=74,
    primary_impact_tick=12,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((2, "dive_whoosh"), (12, "slam"), (18, "punch_1"), (28, "punch_2"), (38, "punch_3")),
    multi_impact_ticks=(
        (18, 1.5, "punch_1", "head"),
        (28, 1.5, "punch_2", "head"),
        (38, 1.5, "punch_3", "head"),
    ),
    poses=(
        TickPoseRow(0,  5,  "thesz_leap",          "idle",              14.0, 24.0, 34.0, 0.0, True, False, None,                                 (0.0, 0.0), True, True,  "none",  2.0, -2.0),
        TickPoseRow(6,  11, "thesz_leap",          "vic_thesz_caught",  28.0, 36.0, 36.0, 4.0, True, False, None,                                 (0.0, 0.0), True, True,  "waist", 2.0, -2.0),
        TickPoseRow(12, 17, "thesz_mount",         "vic_thesz_pinned",  36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(18, 23, "thesz_punch_l",       "vic_thesz_hit_l",   36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(24, 27, "thesz_mount_posture", "vic_thesz_cover",   36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(28, 33, "thesz_punch_r",       "vic_thesz_hit_r",   36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(34, 37, "thesz_mount_posture", "vic_thesz_cover",   36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(38, 45, "thesz_punch_l",       "vic_thesz_hit_l",   36.0,  6.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "waist", 4.0, -4.0),
        TickPoseRow(46, 57, "getup_push",          "down",              20.0,  0.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "none",  2.0,  0.0),
        TickPoseRow(58, 66, "thesz_popup_fist",    "down",               8.0,  0.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "none",  0.0,  0.0),
        TickPoseRow(67, 73, "idle",                "down",               0.0,  0.0, 36.0, 0.0, True, False, None,                                 (0.0, 0.0), True, False, "none",  0.0,  0.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 02 pose key when `<id>_pack02_running_v2.png` is absent
PACK02_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    "bigboot_chamber": ("kick", "idle"),
    "bigboot_chamber_alt": ("kick", "idle"),
    "bigboot_extend": ("kick_ext", "kick", "idle"),
    "bigboot_hold": ("kick_ext", "kick", "idle"),
    "bigboot_land": ("idle",),
    "vic_boot_jaw": ("hit_snap", "hit", "idle"),
    "vic_boot_flyback": ("fall", "hit_snap", "hit", "idle"),
    "vic_boot_stumble": ("hit_stagger", "hit", "idle"),
    "shblock_tuck": ("run", "clothesline", "idle"),
    "shblock_drive": ("clothesline", "haymaker", "run", "idle"),
    "shblock_brake": ("rope_brace", "idle"),
    "shblock_rebound_stagger": ("fall", "hit_snap", "hit", "idle"),
    "vic_chest_impact": ("gut_hit", "hit_snap", "hit", "idle"),
    "vic_armor_recoil": ("block", "rope_brace", "idle"),
    "dk_launch": ("kick", "dive_launch", "idle"),
    "dk_extend_1": ("dropkick", "kick_ext", "kick", "idle"),
    "dk_extend_2": ("dropkick", "kick_ext", "kick", "idle"),
    "dk_apex_hold": ("dropkick", "kick_ext", "kick", "idle"),
    "dk_land_back": ("down", "fall", "idle"),
    "dk_roll_up": ("getup_knee", "getup", "idle"),
    "vic_chest_blast": ("fall", "hit_snap", "hit", "idle"),
    "vic_dk_crumple": ("fall", "vic_overhead_flat", "hit", "idle"),
    "bdog_grab": ("facelock", "grapple_lock", "grapple", "idle"),
    "bdog_headlock_clinch": ("facelock", "grapple_lock", "grapple", "idle"),
    "bdog_run_1": ("run", "facelock", "idle"),
    "bdog_run_2": ("run", "facelock", "idle"),
    "bdog_leap": ("dive_apex", "piledriver_sit", "slam_drive", "idle"),
    "bdog_sit_impact": ("piledriver_sit", "down", "getup", "idle"),
    "vic_bdog_bend": ("vic_facelocked", "gut_hit", "hit", "idle"),
    "vic_bdog_drag": ("vic_facelocked", "run", "hit", "idle"),
    "vic_bdog_air": ("vic_overhead_flat", "fall", "hit", "idle"),
    "vic_bdog_faceplant": ("cg_vic_f5_impact", "roll_belly", "down", "idle"),
    "vic_bdog_skid": ("cg_vic_f5_prone", "roll_belly", "down", "idle"),
    "thesz_leap": ("dive_launch", "clothesline", "run", "idle"),
    "thesz_mount": ("pin_cover", "piledriver_sit", "getup_knee", "idle"),
    "thesz_mount_posture": ("piledriver_sit", "getup_knee", "pin_cover", "idle"),
    "thesz_punch_l": ("punch", "pin_cover", "idle"),
    "thesz_punch_r": ("punch_cross", "haymaker", "punch", "idle"),
    "thesz_popup_fist": ("taunt", "celebrate_arms", "idle"),
    "vic_thesz_caught": ("hit_snap", "hit", "idle"),
    "vic_thesz_pinned": ("down", "vic_mat_bounce", "idle"),
    "vic_thesz_hit_l": ("vic_mat_bounce", "down", "hit", "idle"),
    "vic_thesz_hit_r": ("down", "vic_mat_bounce", "hit", "idle"),
    "vic_thesz_cover": ("down", "idle"),
}

# =============================================================================
#  PACK 03 — CORE CLASSIC GRAPPLES & SLAMS (60 Hz Synchronized Tick Specs!)
#  SCOOP POWERSLAM (58t/34) | SIDEWALK SLAM (56t/34,38) | SAMOAN DROP (64t/38,42)
#  SNAP SUPLEX (48t/22) | ATOMIC DROP v2 (54t/30 -> DIZZY!)
# =============================================================================

# Move 11: Scoop Powerslam (58 ticks / 967 ms, primary impact t=34; NEVER bare "POWERSLAM"!)
SCOOP_POWERSLAM_SPEC = PairedMoveSpec(
    move_id="SCOOP POWERSLAM",
    input_btn="A",
    end_tick=58,
    primary_impact_tick=34,
    secondary_landing_tick=42,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((2, "grab"), (9, "lift"), (25, "whiff"), (34, "slam_heavy"), (35, "mat"), (42, "bounce")),
    poses=(
        TickPoseRow(0,  7,  "pslam_catch",          "vic_pslam_tuck",      0.0, 0.0, 20.0, 12.0, True, False, None, (0.0, 0.0), True, False, "waist",    0.0, 2.0),
        TickPoseRow(8,  15, "pslam_scoop_low",      "vic_pslam_tuck",      4.0, 0.0, 12.0, 34.0, True, False, None, (0.0, 0.0), True, False, "shoulder", 0.0, 4.0),
        TickPoseRow(16, 23, "pslam_shoulder_carry", "vic_pslam_perched",   6.0, 0.0,  4.0, 48.0, True, False, None, (0.0, 0.0), True, False, "shoulder", 0.0, 4.0),
        TickPoseRow(24, 33, "pslam_pivot_turn",     "vic_pslam_whip_arc", 16.0, 0.0, 32.0, 36.0, True, False, None, (0.0, 0.0), True, True,  "shoulder", 0.0, 2.0),
        TickPoseRow(34, 41, "pslam_drive_slam",     "vic_pslam_mat_crush",24.0, 0.0, 48.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
        TickPoseRow(42, 49, "getup_knee",           "vic_mat_bounce",     12.0, 0.0, 50.0,  4.0, True, False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
        TickPoseRow(50, 57, "idle",                 "down",                0.0, 0.0, 52.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
    ),
)

# Move 12: Sidewalk Slam (56 ticks / 933 ms, impact t=34, bounce t=38)
SIDEWALK_SLAM_SPEC = PairedMoveSpec(
    move_id="SIDEWALK SLAM",
    input_btn="B",
    end_tick=56,
    primary_impact_tick=34,
    secondary_landing_tick=38,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((2, "grab"), (10, "lift"), (26, "whiff"), (34, "slam_heavy"), (38, "bounce"), (42, "mat")),
    poses=(
        TickPoseRow(0,  7,  "swslam_waist_hook",  "vic_swslam_tucked",  0.0,  0.0, 14.0,  8.0, True, False, None, (0.0, 0.0), True, False, "waist", -4.0, 6.0),
        TickPoseRow(8,  16, "swslam_side_hoist",  "vic_swslam_horiz",   4.0,  0.0, 16.0, 36.0, True, False, None, (0.0, 0.0), True, False, "waist", -4.0, 8.0),
        TickPoseRow(17, 24, "swslam_apex_hold",   "vic_swslam_horiz",   8.0,  0.0, 18.0, 42.0, True, False, None, (0.0, 0.0), True, False, "waist", -4.0, 8.0),
        TickPoseRow(25, 33, "swslam_pivot_step",  "vic_swslam_horiz",  16.0, 10.0, 26.0, 22.0, True, False, None, (0.0, 0.0), True, True,  "waist", -2.0, 6.0),
        TickPoseRow(34, 37, "swslam_sitout_drop", "vic_swslam_impact", 20.0,  0.0, 32.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",  -2.0, 6.0),
        TickPoseRow(38, 44, "swslam_sitout_drop", "vic_mat_bounce",    20.0,  0.0, 34.0,  6.0, True, False, None, (0.0, 0.0), True, False, "none",  -2.0, 6.0),
        TickPoseRow(45, 50, "getup_knee",         "down",              10.0,  0.0, 36.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",   0.0, 4.0),
        TickPoseRow(51, 55, "idle",               "down",               0.0,  0.0, 36.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
    ),
)

# Move 13: Samoan Drop (64 ticks / 1,067 ms, impact t=38, bounce t=42)
SAMOAN_DROP_SPEC = PairedMoveSpec(
    move_id="SAMOAN DROP",
    input_btn="A",
    end_tick=64,
    primary_impact_tick=38,
    secondary_landing_tick=42,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((2, "grab"), (10, "lift"), (20, "step_run"), (28, "whiff"), (38, "slam_heavy"), (42, "bounce"), (46, "mat")),
    poses=(
        TickPoseRow(0,  8,  "samoan_fireman_load", "vic_samoan_drape",     0.0,  0.0,  10.0, 26.0, True,  False, None, (0.0, 0.0), True, False, "shoulder", 0.0, 2.0),
        TickPoseRow(9,  18, "samoan_carry_stand",  "vic_samoan_drape",     2.0,  0.0,   4.0, 46.0, True,  False, None, (0.0, 0.0), True, False, "shoulder", 0.0, 2.0),
        TickPoseRow(19, 26, "samoan_step_set",     "vic_samoan_drape",    -4.0,  0.0,  -2.0, 46.0, True,  False, None, (0.0, 0.0), True, False, "shoulder", 0.0, 2.0),
        TickPoseRow(27, 37, "samoan_leap_back",    "vic_samoan_air_arch",-18.0, 28.0, -20.0, 38.0, False, False, None, (0.0, 0.0), True, True,  "shoulder", 0.0, 2.0),
        TickPoseRow(38, 41, "samoan_bridge_land",  "vic_samoan_flatten", -26.0,  0.0, -28.0,  4.0, False, False, None, (0.0, 0.0), True, False, "none",     0.0, 2.0),
        TickPoseRow(42, 49, "samoan_bridge_land",  "vic_mat_bounce",     -26.0,  0.0, -32.0,  8.0, False, False, None, (0.0, 0.0), True, False, "none",     0.0, 2.0),
        TickPoseRow(50, 57, "getup_push",          "down",               -12.0,  0.0, -34.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
        TickPoseRow(58, 63, "idle",                "down",                 0.0,  0.0, -34.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
    ),
)

# Move 14: Snap Suplex (48 ticks / 800 ms, primary impact t=22; shortened 7-tick reversal window!)
SNAP_SUPLEX_SPEC = PairedMoveSpec(
    move_id="SNAP SUPLEX",
    input_btn="A",
    end_tick=48,
    primary_impact_tick=22,
    secondary_landing_tick=30,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((1, "grab"), (7, "lift"), (10, "whiff"), (22, "slam"), (24, "mat"), (30, "bounce")),
    poses=(
        TickPoseRow(0,  6,  "snapsup_front_lock",   "vic_facelocked",         0.0,  0.0,  18.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "facelock", 0.0, 0.0),
        TickPoseRow(7,  13, "snapsup_whip_lift",    "vic_snapsup_shoot",     -4.0,  6.0,   6.0, 52.0, True,  False, None, (0.0, 0.0), True, True,  "facelock", 0.0, 0.0),
        TickPoseRow(14, 21, "snapsup_fast_arch",    "vic_snapsup_whip_apex",-14.0, 14.0, -24.0, 34.0, False, False, None, (0.0, 0.0), True, True,  "facelock", 0.0, 0.0),
        TickPoseRow(22, 29, "snapsup_land_back",    "vic_snapsup_slam",     -18.0,  0.0, -44.0,  0.0, False, False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
        TickPoseRow(30, 38, "snapsup_sit_recovery", "vic_mat_bounce",       -10.0,  0.0, -46.0,  5.0, True,  False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
        TickPoseRow(39, 47, "idle",                 "down",                   0.0,  0.0, -46.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",     0.0, 0.0),
    ),
)

# Move 15: Atomic Drop v2 Upgrade (54 ticks / 900 ms, knee-spike t=30 -> DIZZY!)
ATOMIC_DROP_V2_SPEC = PairedMoveSpec(
    move_id="ATOMIC DROP",
    input_btn="B",
    end_tick=54,
    primary_impact_tick=30,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="dizzy",
    sfx_ticks=((2, "grab"), (16, "lift"), (30, "kick"), (38, "dizzy")),
    poses=(
        TickPoseRow(0,  7,  "atom_rear_waist", "idle",                  0.0, 0.0, 18.0,  0.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(8,  15, "atom_rear_cinch", "idle",                  2.0, 0.0, 16.0,  0.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(16, 23, "atom_hoist_up",   "vic_atom_hoisted",      4.0, 0.0, 18.0, 34.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(24, 29, "atom_knee_cock",  "vic_atom_hoisted",      6.0, 0.0, 20.0, 24.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(30, 36, "atom_knee_spike", "vic_atom_tailbone_hit", 8.0, 0.0, 22.0, 16.0, False, True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(37, 45, "atom_shove_off",  "vic_atom_hop_clutch",   4.0, 0.0, 42.0,  4.0, True,  True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(46, 53, "idle",            "dizzy_sway_l",          0.0, 0.0, 48.0,  0.0, True,  True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 03 pose key when `<id>_pack03_grapples_v2.png` is absent
PACK03_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    "pslam_catch": ("scoop_crouch", "grapple_lock", "grapple", "idle"),
    "pslam_scoop_low": ("fg_scoop_lift", "scoop_crouch", "cradle_lift", "idle"),
    "pslam_shoulder_carry": ("cradle_lift", "overhead_hold", "lift", "idle"),
    "pslam_strain_hold": ("cradle_lift", "overhead_hold", "lift", "idle"),
    "pslam_pivot_turn": ("hg_sb_pivot_1", "slam_drive", "cradle_lift", "idle"),
    "pslam_drive_slam": ("hg_sb_impact_low", "slam_drive", "getup_knee", "idle"),
    "vic_pslam_tuck": ("vic_cradled", "hit_stagger", "hit", "idle"),
    "vic_pslam_perched": ("vic_overhead_flat", "vic_cradled", "fall", "idle"),
    "vic_pslam_whip_arc": ("fg_vic_bs_descend", "vic_overhead_flat", "fall", "idle"),
    "vic_pslam_mat_crush": ("vic_mat_bounce", "down", "fall", "idle"),
    "swslam_waist_hook": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "swslam_side_hoist": ("cradle_lift", "fg_scoop_lift", "lift", "idle"),
    "swslam_apex_hold": ("fg_cradle_hold", "cradle_lift", "lift", "idle"),
    "swslam_pivot_step": ("slam_drive", "cradle_lift", "idle"),
    "swslam_sitout_drop": ("piledriver_sit", "slam_drive", "getup_knee", "idle"),
    "vic_swslam_tucked": ("vic_cradled", "hit", "idle"),
    "vic_swslam_horiz": ("vic_overhead_flat", "vic_cradled", "fall", "idle"),
    "vic_swslam_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    "samoan_fireman_load": ("cg_f5_prep_low", "scoop_crouch", "grapple", "idle"),
    "samoan_carry_stand": ("cg_f5_carry_hold", "overhead_hold", "lift", "idle"),
    "samoan_step_set": ("cg_f5_carry_settle", "overhead_hold", "lift", "idle"),
    "samoan_leap_back": ("suplex_bridge", "mg_sup_fall_2", "fall", "idle"),
    "samoan_bridge_land": ("mg_sup_impact", "suplex_bridge", "down", "idle"),
    "vic_samoan_drape": ("cg_vic_f5_carry_horiz", "vic_overhead_flat", "vic_cradled", "idle"),
    "vic_samoan_air_arch": ("vic_overhead_flat", "fall", "hit", "idle"),
    "vic_samoan_flatten": ("vic_mat_bounce", "down", "fall", "idle"),
    "snapsup_front_lock": ("facelock", "grapple_lock", "grapple", "idle"),
    "snapsup_whip_lift": ("suplex_hold", "mg_sup_apex", "lift", "idle"),
    "snapsup_fast_arch": ("suplex_bridge", "mg_sup_fall_2", "fall", "idle"),
    "snapsup_land_back": ("mg_sup_impact", "down", "idle"),
    "snapsup_sit_recovery": ("getup_elbow", "getup_knee", "getup", "idle"),
    "vic_snapsup_shoot": ("vic_suplex_vert", "mg_vic_sup_inverted", "fall", "idle"),
    "vic_snapsup_whip_apex": ("mg_vic_sup_desc_1", "vic_overhead_flat", "fall", "idle"),
    "vic_snapsup_slam": ("vic_mat_bounce", "down", "fall", "idle"),
    "atom_rear_waist": ("atomic_scoop", "grapple_waistlock", "grapple", "idle"),
    "atom_rear_cinch": ("atomic_scoop", "grapple_waistlock", "grapple", "idle"),
    "atom_hoist_up": ("atomic_hoist", "lift", "grapple", "idle"),
    "atom_knee_cock": ("fg_bb_knee_ready", "atomic_hoist", "lift", "idle"),
    "atom_knee_spike": ("atomic_knee_spike", "fg_bb_knee_impact", "kick", "idle"),
    "atom_shove_off": ("whip_hurl", "punch", "idle"),
    "vic_atom_hoisted": ("vic_cradled", "hit_stagger", "hit", "idle"),
    "vic_atom_tailbone_hit": ("vic_tailbone_hop", "gut_hit", "hit_snap", "hit", "idle"),
    "vic_atom_hop_clutch": ("vic_tailbone_hop", "dizzy_sway_l", "hit", "idle"),
    "vic_atom_stumble_fwd": ("dizzy_sway_l", "hit_stagger", "hit", "idle"),
}

# =============================================================================
#  PACK 04 — REAR WAISTLOCK & TECHNICAL SUPLEXES (60 Hz Synchronized Tick Specs!)
#  GERMAN SUPLEX (62t/28,33) | BELLY-TO-BELLY SUPLEX (56t/32,36) | BACK DROP v2 (52t/32,36)
#  RUSSIAN LEG SWEEP (48t/24,30) | FULL NELSON SLAM (60t/38,42)
# =============================================================================

# Move 16: German Suplex (62 ticks / 1,033 ms, impact t=28, bounce t=33; germ_bridge vs germ_release!)
GERMAN_SUPLEX_SPEC = PairedMoveSpec(
    move_id="GERMAN SUPLEX",
    input_btn="A",
    end_tick=62,
    primary_impact_tick=28,
    secondary_landing_tick=33,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((3, "grab"), (10, "lift"), (20, "whiff"), (28, "slam_heavy"), (33, "bounce"), (43, "mat")),
    poses=(
        TickPoseRow(0,  8,  "germ_waistlock",   "vic_germ_trapped",   0.0,  0.0,  16.0,  0.0, False, True,  None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(9,  18, "germ_arch_1",      "vic_germ_air_1",    -8.0, 12.0, -14.0, 62.0, False, False, None, (0.0, 0.0), True, True,  "waist", 0.0, 0.0),
        TickPoseRow(19, 27, "germ_arch_2",      "vic_germ_inv",     -20.0, 18.0, -54.0, 48.0, False, False, None, (0.0, 0.0), True, True,  "waist", 0.0, 0.0),
        TickPoseRow(28, 32, "germ_bridge",      "vic_germ_spike",   -28.0,  0.0, -84.0,  0.0, False, False, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(33, 42, "germ_bridge_hold", "vic_mat_bounce",   -28.0,  0.0, -90.0,  6.0, False, False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(43, 52, "getup_knee",       "down",             -12.0,  0.0, -92.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(53, 61, "idle",             "down",               0.0,  0.0, -92.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Move 17: Belly-to-Belly Suplex (56 ticks / 933 ms, impact t=32, bounce t=36; NEVER bare "BELLY-TO-BELLY"!)
BELLY_TO_BELLY_SUPLEX_SPEC = PairedMoveSpec(
    move_id="BELLY-TO-BELLY SUPLEX",
    input_btn="B",
    end_tick=56,
    primary_impact_tick=32,
    secondary_landing_tick=36,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (12, "lift"), (24, "whiff"), (32, "slam_heavy"), (36, "bounce"), (44, "mat")),
    poses=(
        TickPoseRow(0,  10, "b2b_clasp",   "vic_b2b_hugged",   0.0,  0.0,  16.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(11, 23, "b2b_arch",    "vic_b2b_launch",  -6.0, 10.0, -12.0, 74.0, True,  False, None, (0.0, 0.0), True, True,  "waist", 0.0, 0.0),
        TickPoseRow(24, 31, "b2b_release", "vic_b2b_flip",   -16.0,  8.0, -62.0, 46.0, False, False, None, (0.0, 0.0), True, True,  "none",  0.0, 0.0),
        TickPoseRow(32, 35, "b2b_land",    "vic_b2b_impact", -20.0,  0.0, -92.0,  0.0, False, False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(36, 43, "b2b_land",    "vic_mat_bounce", -20.0,  0.0, -96.0,  7.0, False, False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(44, 50, "getup_push",  "down",           -10.0,  0.0, -98.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(51, 55, "idle",        "down",             0.0,  0.0, -98.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Move 18: Back Drop v2 Upgrade (52 ticks / 867 ms, impact t=32, bounce t=36; attacker="idle", defender="down")
BACK_DROP_V2_SPEC = PairedMoveSpec(
    move_id="BACK DROP",
    input_btn="A",
    end_tick=52,
    primary_impact_tick=32,
    secondary_landing_tick=36,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((3, "grab"), (11, "lift"), (22, "whiff"), (32, "slam"), (36, "bounce"), (42, "mat")),
    poses=(
        TickPoseRow(0,  9,  "bdrop_duck",   "vic_bdrop_lock",    0.0, 0.0,  16.0,  0.0, False, True,  None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(10, 21, "bdrop_hoist",  "vic_bdrop_high",    6.0, 0.0,   4.0, 68.0, False, False, None, (0.0, 0.0), True, False, "waist", 0.0, 2.0),
        TickPoseRow(22, 31, "bdrop_fall",   "vic_bdrop_desc",   16.0, 8.0, -46.0, 38.0, False, False, None, (0.0, 0.0), True, True,  "waist", 0.0, 2.0),
        TickPoseRow(32, 35, "bdrop_impact", "vic_bdrop_impact", 24.0, 0.0, -78.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(36, 41, "bdrop_impact", "vic_mat_bounce",   24.0, 0.0, -80.0,  6.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(42, 47, "getup_knee",   "down",             12.0, 0.0, -82.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(48, 51, "idle",         "down",              0.0, 0.0, -82.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Move 19: Russian Leg Sweep (48 ticks / 800 ms, impact t=24, bounce t=30; head + legs wear!)
RUSSIAN_LEG_SWEEP_SPEC = PairedMoveSpec(
    move_id="RUSSIAN LEG SWEEP",
    input_btn="X",
    end_tick=48,
    primary_impact_tick=24,
    secondary_landing_tick=30,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (13, "whiff"), (24, "slam"), (25, "mat"), (30, "bounce")),
    poses=(
        TickPoseRow(0,  11, "rls_hook",     "vic_rls_hooked",   0.0,  0.0,  12.0,  0.0, True, False, None, (0.0, 0.0), True, False, "collar", 4.0, -4.0),
        TickPoseRow(12, 18, "rls_sweep",    "vic_rls_fall",   -14.0, 12.0,  -8.0, 16.0, True, False, None, (0.0, 0.0), True, True,  "collar", 4.0, -4.0),
        TickPoseRow(19, 23, "rls_leg_trip", "vic_rls_fall",   -28.0,  6.0, -26.0,  8.0, True, False, None, (0.0, 0.0), True, True,  "collar", 4.0, -4.0),
        TickPoseRow(24, 29, "rls_land",     "vic_rls_impact", -34.0,  0.0, -34.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",   4.0, -4.0),
        TickPoseRow(30, 39, "getup_push",   "vic_mat_bounce", -16.0,  0.0, -36.0,  4.0, True, False, None, (0.0, 0.0), True, False, "none",   2.0, -2.0),
        TickPoseRow(40, 47, "idle",         "down",             0.0,  0.0, -36.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none",   0.0,  0.0),
    ),
)

# Move 20: Full Nelson Slam (60 ticks / 1,000 ms, impact t=38, bounce t=42; dominant upright finish!)
FULL_NELSON_SLAM_SPEC = PairedMoveSpec(
    move_id="FULL NELSON SLAM",
    input_btn="X",
    end_tick=60,
    primary_impact_tick=38,
    secondary_landing_tick=42,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (16, "lift"), (30, "whiff"), (38, "slam_heavy"), (42, "bounce")),
    poses=(
        TickPoseRow(0,  14, "fn_lock",         "vic_fn_trapped",   0.0, 0.0, 16.0,  0.0, False, True,  None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(15, 22, "fn_lift",         "vic_fn_dangling",  2.0, 0.0, 18.0, 36.0, False, True,  None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(23, 28, "fn_shake_strain", "vic_fn_dangling",  4.0, 0.0, 20.0, 38.0, False, True,  None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(29, 37, "fn_whip",         "vic_fn_desc",     12.0, 0.0, 48.0, 22.0, True,  False, None, (0.0, 0.0), True, True,  "waist", 0.0, 0.0),
        TickPoseRow(38, 41, "fn_release",      "vic_fn_impact",   16.0, 0.0, 74.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(42, 50, "fn_release",      "vic_mat_bounce",  14.0, 0.0, 76.0,  7.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(51, 59, "idle",            "down",             0.0, 0.0, 76.0,  0.0, True,  False, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 04 pose key when `<id>_pack04_rear_v2.png` is absent
PACK04_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    "germ_waistlock": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "germ_arch_1": ("suplex_hold", "mg_sup_lift_mid", "lift", "idle"),
    "germ_arch_2": ("suplex_bridge", "mg_sup_fall_2", "fall", "idle"),
    "germ_bridge": ("suplex_bridge", "mg_sup_impact", "down", "idle"),
    "germ_bridge_hold": ("suplex_bridge", "mg_sup_impact", "down", "idle"),
    "germ_release": ("mg_sup_impact", "down", "fall", "idle"),
    "vic_germ_trapped": ("hit_stagger", "grapple_lock", "idle"),
    "vic_germ_air_1": ("vic_suplex_vert", "mg_vic_sup_diag_up", "fall", "idle"),
    "vic_germ_inv": ("mg_vic_sup_inverted", "vic_suplex_vert", "fall", "idle"),
    "vic_germ_spike": ("vic_mat_bounce", "down", "fall", "idle"),
    "b2b_clasp": ("grapple_lock", "scoop_crouch", "grapple", "idle"),
    "b2b_catch_brace": ("scoop_crouch", "grapple_lock", "grapple", "idle"),
    "b2b_arch": ("suplex_hold", "overhead_hold", "lift", "idle"),
    "b2b_release": ("suplex_bridge", "mg_sup_fall_2", "fall", "idle"),
    "b2b_land": ("mg_sup_impact", "down", "idle"),
    "vic_b2b_hugged": ("grapple_lock", "hit_stagger", "idle"),
    "vic_b2b_launch": ("vic_cradled", "vic_suplex_vert", "fall", "idle"),
    "vic_b2b_flip": ("vic_overhead_flat", "fall", "hit", "idle"),
    "vic_b2b_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    "bdrop_duck": ("backdrop_duck", "scoop_crouch", "grapple", "idle"),
    "bdrop_hip_set": ("backdrop_duck", "scoop_crouch", "grapple", "idle"),
    "bdrop_hoist": ("backdrop_launch", "lift", "cradle_lift", "idle"),
    "bdrop_fall": ("slam_drive", "backdrop_launch", "fall", "idle"),
    "bdrop_impact": ("piledriver_sit", "getup_knee", "down", "idle"),
    "vic_bdrop_lock": ("grapple_lock", "hit_stagger", "idle"),
    "vic_bdrop_high": ("vic_overhead_flat", "vic_cradled", "fall", "idle"),
    "vic_bdrop_desc": ("fg_vic_bs_descend", "vic_overhead_flat", "fall", "idle"),
    "vic_bdrop_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    "rls_hook": ("facelock", "grapple_lock", "grapple", "idle"),
    "rls_sweep": ("fg_ddt_fall", "suplex_bridge", "fall", "idle"),
    "rls_leg_trip": ("fg_ddt_fall", "fall", "down", "idle"),
    "rls_land": ("fg_ddt_land", "down", "idle"),
    "vic_rls_hooked": ("vic_facelocked", "hit_stagger", "hit", "idle"),
    "vic_rls_fall": ("fall", "vic_overhead_flat", "hit", "idle"),
    "vic_rls_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    "fn_lock": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "fn_lift": ("overhead_hold", "lift", "grapple", "idle"),
    "fn_shake_strain": ("overhead_hold", "lift", "grapple", "idle"),
    "fn_whip": ("slam_drive", "whip_hurl", "lift", "idle"),
    "fn_release": ("taunt", "slam_drive", "idle"),
    "vic_fn_trapped": ("grapple_headlock_vic", "hit_stagger", "hit", "idle"),
    "vic_fn_dangling": ("vic_cradled", "hit_stagger", "hit", "idle"),
    "vic_fn_desc": ("fg_vic_bs_descend", "vic_overhead_flat", "fall", "idle"),
    "vic_fn_impact": ("vic_mat_bounce", "down", "fall", "idle"),
}

# =============================================================================
#  PACK 05 — GROUND ATTACKS & CLASSIC SUBMISSIONS (60 Hz Synchronized Specs!)
#  LEG DROP (44t/22) | FIST DROP (46t/25) | BOSTON CRAB | CAMEL CLUTCH | ABDOMINAL STRETCH
# =============================================================================

# Move 21: Standing / Running Leg Drop (44 ticks / 733 ms, peak z=46, impact t=22; distinct from Hogan's ATOMIC LEG DROP!)
LEG_DROP_SPEC = PairedMoveSpec(
    move_id="LEG DROP",
    input_btn="Y",
    end_tick=44,
    primary_impact_tick=22,
    secondary_landing_tick=27,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((1, "step_run"), (10, "whiff"), (22, "slam"), (27, "bounce"), (34, "mat")),
    poses=(
        TickPoseRow(0,  7,  "legdrop_run_hop",    "down",           6.0, 18.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", -4.0, 0.0),
        TickPoseRow(8,  15, "legdrop_jump",       "down",          16.0, 38.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", -4.0, 0.0),
        TickPoseRow(16, 21, "legdrop_apex",       "down",          24.0, 46.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", -4.0, 0.0),
        TickPoseRow(22, 26, "legdrop_land",       "vic_mat_bounce",26.0,  0.0, 26.0, 4.0, False, True, None, (0.0, 0.0), True, False, "none", -4.0, 0.0),
        TickPoseRow(27, 33, "legdrop_sit_bounce", "down",          22.0,  2.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", -2.0, 0.0),
        TickPoseRow(34, 40, "getup_push",         "down",          10.0,  0.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(41, 43, "idle",               "down",           0.0,  0.0, 26.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Move 22: Bionic Elbow / Theatrical Fist Drop (46 ticks / 767 ms, peak z=34, impact t=25; showman +10 mom!)
FIST_DROP_SPEC = PairedMoveSpec(
    move_id="FIST DROP",
    input_btn="Y",
    end_tick=46,
    primary_impact_tick=25,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "crowd_pop_light"), (15, "whiff"), (25, "punch_3"), (25, "mat")),
    poses=(
        TickPoseRow(0,  7,  "fdrop_taunt_shake",  "down",           0.0,  0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", -4.0, 0.0),
        TickPoseRow(8,  14, "fdrop_windup",       "down",           4.0,  0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", -4.0, 0.0),
        TickPoseRow(15, 24, "fdrop_leap",         "down",          16.0, 34.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", -4.0, 0.0),
        TickPoseRow(25, 29, "fdrop_impact",       "vic_mat_bounce",20.0,  0.0, 22.0, 4.0, False, True, None, (0.0, 0.0), True, False, "none", -4.0, 0.0),
        TickPoseRow(30, 36, "fdrop_kneel_follow", "down",          16.0,  0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", -2.0, 0.0),
        TickPoseRow(37, 42, "getup_rise",         "down",           6.0,  0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
        TickPoseRow(43, 45, "idle",               "down",           0.0,  0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",  0.0, 0.0),
    ),
)

# Move 23: Boston Crab Lock-In & 4-Cel Wrench Reference Spec (lock-in 28t + 4-cel 7t/cel = 56t)
BOSTON_CRAB_SPEC = PairedMoveSpec(
    move_id="BOSTON CRAB",
    input_btn="X",
    end_tick=56,
    primary_impact_tick=28,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (28, "impact_grunt"), (49, "impact_grunt")),
    poses=(
        TickPoseRow(0,  7,  "crab_grab",        "down",                0.0, 0.0, 24.0, 0.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(8,  14, "crab_ankle_cinch", "vic_crab_turn",       6.0, 0.0, 24.0, 6.0, False, True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(15, 27, "crab_stepover",    "vic_crab_prone",     14.0, 0.0, 26.0, 0.0, True,  True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(28, 34, "crab_sit_1",       "vic_crab_arch_1",    16.0, 0.0, 32.0, 0.0, True,  True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(35, 41, "crab_sit_2",       "vic_crab_arch_2",    18.0, 0.0, 34.0, 0.0, True,  True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(42, 48, "crab_sit_1",       "vic_crab_crawl",     20.0, 0.0, 38.0, 0.0, True,  True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
        TickPoseRow(49, 55, "crab_sit_2",       "vic_crab_rope_reach",22.0, 0.0, 40.0, 0.0, True,  True, None, (0.0, 0.0), True, False, "waist", 0.0, 0.0),
    ),
)

# Move 24: Camel Clutch Lock-In & 4-Cel Chin-Pull Reference Spec (lock-in 30t + 4-cel 8t/cel = 62t)
CAMEL_CLUTCH_SPEC = PairedMoveSpec(
    move_id="CAMEL CLUTCH",
    input_btn="X",
    end_tick=62,
    primary_impact_tick=30,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((6, "grab"), (16, "crowd_boo"), (30, "impact_grunt"), (54, "impact_grunt")),
    poses=(
        TickPoseRow(0,  8,  "clutch_mount",      "cg_vic_f5_prone",     8.0, 0.0, 12.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(9,  14, "clutch_thigh_hook", "cg_vic_f5_prone",    10.0, 0.0, 12.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(15, 29, "clutch_lock",       "vic_clutch_lift",    10.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(30, 37, "clutch_pull_1",     "vic_clutch_strain_1",10.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(38, 45, "clutch_pull_2",     "vic_clutch_strain_2",10.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(46, 53, "clutch_knee_brace", "vic_clutch_strain_1",10.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(54, 61, "clutch_pull_2",     "vic_clutch_strain_2",10.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
    ),
)

# Move 25: Abdominal Stretch Lock-In & 4-Cel Standing Wrench Reference Spec (lock-in 26t + 4-cel 9t/cel = 62t)
ABDOMINAL_STRETCH_SPEC = PairedMoveSpec(
    move_id="ABDOMINAL STRETCH",
    input_btn="X",
    end_tick=62,
    primary_impact_tick=26,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="idle",
    sfx_ticks=((5, "grab"), (26, "impact_grunt")),
    poses=(
        TickPoseRow(0,  6,  "ab_enter",         "vic_ab_caught",   0.0, 0.0, 12.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(7,  13, "ab_grapevine_set", "vic_ab_caught",   2.0, 0.0, 12.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(14, 25, "ab_lock",          "vic_ab_stretch",  4.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(26, 34, "ab_wrench",        "vic_ab_strain_1", 4.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(35, 43, "ab_rope_cheat",    "vic_ab_rope_pull",4.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(44, 52, "ab_ref_glance",    "vic_ab_strain_1", 4.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
        TickPoseRow(53, 61, "ab_wrench",        "vic_ab_strain_2", 4.0, 0.0, 14.0, 0.0, True, True, None, (0.0, 0.0), True, False, "waist", 2.0, -2.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 05 pose key when `<id>_pack05_ground_v2.png` is absent
PACK05_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    # Move 21: LEG DROP
    "legdrop_jump": ("dive_launch", "elbow_jump", "kick", "idle"),
    "legdrop_apex": ("dive_apex", "fall", "down", "idle"),
    "legdrop_land": ("down", "piledriver_sit", "idle"),
    "legdrop_run_hop": ("run", "dive_launch", "idle"),
    "legdrop_sit_bounce": ("getup_push", "getup_knee", "getup", "idle"),
    # Move 22: FIST DROP
    "fdrop_windup": ("taunt", "overhead_hold", "lift", "idle"),
    "fdrop_leap": ("elbow_dive", "dive_apex", "punch", "idle"),
    "fdrop_impact": ("getup_knee", "piledriver_sit", "slam_drive", "idle"),
    "fdrop_taunt_shake": ("taunt", "lift", "idle"),
    "fdrop_kneel_follow": ("getup_knee", "piledriver_sit", "idle"),
    # Move 23: BOSTON CRAB
    "crab_grab": ("scoop_crouch", "getup_knee", "grapple", "idle"),
    "crab_stepover": ("grapple_lock", "grapple", "idle"),
    "crab_sit_1": ("getup_knee", "piledriver_sit", "grapple", "idle"),
    "crab_sit_2": ("piledriver_sit", "getup_knee", "grapple", "idle"),
    "crab_ankle_cinch": ("scoop_crouch", "getup_knee", "grapple", "idle"),
    "crab_single_leg_var": ("getup_knee", "piledriver_sit", "grapple", "idle"),
    "vic_crab_turn": ("vic_mat_bounce", "fall", "down", "idle"),
    "vic_crab_prone": ("cg_vic_f5_prone", "roll_belly", "down", "idle"),
    "vic_crab_arch_1": ("cg_vic_f5_prone", "vic_mat_bounce", "down", "idle"),
    "vic_crab_arch_2": ("vic_mat_bounce", "cg_vic_f5_prone", "down", "idle"),
    "vic_crab_crawl": ("cg_vic_f5_prone", "roll_belly", "down", "idle"),
    "vic_crab_rope_reach": ("cg_vic_f5_prone", "roll_belly", "down", "idle"),
    # Move 24: CAMEL CLUTCH
    "clutch_mount": ("getup_knee", "piledriver_sit", "grapple", "idle"),
    "clutch_thigh_hook": ("scoop_crouch", "getup_knee", "grapple", "idle"),
    "clutch_lock": ("getup_knee", "grapple_lock", "grapple", "idle"),
    "clutch_pull_1": ("getup_knee", "piledriver_sit", "grapple", "idle"),
    "clutch_pull_2": ("piledriver_sit", "getup_knee", "grapple", "idle"),
    "clutch_knee_brace": ("getup_knee", "piledriver_sit", "grapple", "idle"),
    "vic_clutch_lift": ("cg_vic_f5_prone", "vic_mat_bounce", "down", "idle"),
    "vic_clutch_strain_1": ("cg_vic_f5_prone", "vic_mat_bounce", "down", "idle"),
    "vic_clutch_strain_2": ("vic_mat_bounce", "cg_vic_f5_prone", "down", "idle"),
    "vic_clutch_escape_surge": ("getup_push", "getup_knee", "getup", "idle"),
    # Move 25: ABDOMINAL STRETCH
    "ab_enter": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "ab_grapevine_set": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "ab_lock": ("grapple_waistlock", "grapple_hold_dom", "grapple", "idle"),
    "ab_wrench": ("grapple_waistlock", "grapple_drive", "grapple", "idle"),
    "ab_rope_cheat": ("grapple_waistlock", "grapple_drive", "grapple", "idle"),
    "ab_ref_glance": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "vic_ab_caught": ("hit_stagger", "grapple_headlock_vic", "hit", "idle"),
    "vic_ab_stretch": ("hit_stagger", "gut_hit", "hit", "idle"),
    "vic_ab_strain_1": ("gut_hit", "hit_stagger", "hit", "idle"),
    "vic_ab_strain_2": ("hit_stagger", "gut_hit", "hit", "idle"),
    "vic_ab_rope_pull": ("hit_stagger", "gut_hit", "hit", "idle"),
    "vic_ab_hip_counter": ("hiptoss_hurl", "whip_hurl", "slam_drive", "idle"),
}

# =============================================================================
#  PACK 06 — CORNER TURNBUCKLE & TOP-ROPE HIGH-FLYING (60 Hz Synchronized Specs!)
#  CORNER 10-PUNCH (86t) | STINGER SPLASH / AVALANCHE (48t/22) | SUPERPLEX (96t/68)
#  FLYING CROSSBODY (44t/25) | FROG SPLASH (50t/32)
# =============================================================================

# Move 26: Corner 10-Punch Mount (86 ticks / 1,433 ms, 5 arcade punch beats at t=18, 28, 38, 48, 58!)
CORNER_10_PUNCH_SPEC = PairedMoveSpec(
    move_id="CORNER 10-PUNCH",
    input_btn="X",
    end_tick=86,
    primary_impact_tick=None,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((6, "rope"),),
    multi_impact_ticks=(
        (18, 1.0, "punch_1", "head"),
        (28, 1.0, "punch_2", "head"),
        (38, 1.0, "punch_1", "head"),
        (48, 1.0, "punch_2", "head"),
        (58, 1.0, "punch_3", "head"),
    ),
    poses=(
        TickPoseRow(0,  14, "c10_climb",     "corner_stun",   18.0, 28.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(15, 17, "c10_wind",      "corner_stun",   22.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(18, 23, "c10_punch",     "vic_c10_hit_1", 24.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(24, 27, "c10_wind",      "vic_c10_hit_1", 22.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(28, 33, "c10_punch_alt", "vic_c10_hit_2", 24.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(34, 37, "c10_wind",      "vic_c10_hit_2", 22.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(38, 43, "c10_punch",     "vic_c10_hit_1", 24.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(44, 47, "c10_wind",      "vic_c10_hit_1", 22.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(48, 53, "c10_punch_alt", "vic_c10_hit_2", 24.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(54, 57, "c10_wind",      "vic_c10_hit_2", 22.0, 34.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(58, 63, "c10_fist_pump", "vic_c10_slump", 24.0, 36.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(64, 75, "c10_hop_off",   "fall",           8.0, 12.0, 20.0, 4.0, False, True, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(76, 85, "idle",          "down",           0.0,  0.0, 14.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
    ),
)

# Move 27: Stinger Splash / Corner Avalanche (48 ticks / 800 ms, impact t=22, bounce t=42)
STINGER_SPLASH_SPEC = PairedMoveSpec(
    move_id="STINGER SPLASH",
    input_btn="A",
    end_tick=48,
    primary_impact_tick=22,
    secondary_landing_tick=42,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((11, "dive_whoosh"), (22, "corner_crash"), (40, "mat"), (42, "bounce")),
    poses=(
        TickPoseRow(0,  10, "run",               "corner_stun",         14.0,  0.0, 44.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(11, 21, "csplash_leap",      "corner_stun",         32.0, 42.0, 44.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(22, 28, "csplash_impact",    "vic_csplash_squash",  40.0, 28.0, 44.0, 2.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(29, 37, "csplash_land",      "vic_csplash_rebound", 22.0,  0.0, 34.0, 6.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(38, 43, "csplash_backpedal", "fall",                 8.0,  0.0, 26.0, 2.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(44, 47, "idle",              "down",                 0.0,  0.0, 24.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
    ),
)

# Move 28: Superplex (96 ticks / 1,600 ms, peak z=132, mega mat crash t=68, bounce t=74; cruiser & heavy only!)
SUPERPLEX_SPEC = PairedMoveSpec(
    move_id="SUPERPLEX",
    input_btn="X",
    end_tick=96,
    primary_impact_tick=68,
    secondary_landing_tick=74,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((18, "rope"), (46, "lift"), (68, "slam_finisher"), (74, "bounce")),
    poses=(
        TickPoseRow(0,  14, "splex_hoist",    "vic_splex_perch",     24.0, 18.0,  38.0,  64.0, False, True,  None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(15, 22, "splex_step_up",  "vic_splex_perch",     28.0, 42.0,  40.0,  92.0, False, True,  None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(23, 31, "climb_l",        "vic_splex_dazed_top", 30.0, 56.0,  40.0,  92.0, False, True,  None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(32, 40, "climb_r",        "vic_splex_dazed_top", 30.0, 64.0,  40.0,  92.0, False, True,  None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(41, 52, "splex_lock_top", "vic_splex_lock_top",  30.0, 68.0,  38.0,  96.0, False, True,  None, (0.0, 0.0), True, False, "collar", 0.0, 0.0),
        TickPoseRow(53, 60, "splex_arc_1",    "vic_splex_inv_1",     10.0, 88.0,   6.0, 132.0, False, True,  None, (0.0, 0.0), True, True,  "collar", 0.0, 0.0),
        TickPoseRow(61, 67, "splex_arc_2",    "vic_splex_inv_2",    -18.0, 46.0, -38.0,  68.0, False, False, None, (0.0, 0.0), True, True,  "collar", 0.0, 0.0),
        TickPoseRow(68, 73, "splex_impact",   "vic_splex_impact",   -28.0,  0.0, -64.0,   0.0, False, False, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(74, 82, "down",           "vic_mat_bounce",     -28.0,  0.0, -68.0,  10.0, False, False, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(83, 90, "getup_elbow",    "down",               -14.0,  0.0, -70.0,   0.0, False, True,  None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
        TickPoseRow(91, 95, "idle",           "down",                 0.0,  0.0, -70.0,   0.0, False, True,  None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
    ),
)

# Move 29: Flying Crossbody (44 ticks / 733 ms, impact t=25, bounce t=34; pin-ready top-rope press!)
FLYING_CROSSBODY_SPEC = PairedMoveSpec(
    move_id="FLYING CROSSBODY",
    input_btn="A",
    end_tick=44,
    primary_impact_tick=25,
    secondary_landing_tick=34,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((2, "dive_whoosh"), (25, "slam"), (34, "bounce")),
    poses=(
        TickPoseRow(0,  8,  "xbody_launch",     "idle",              12.0, 96.0, 78.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(9,  24, "xbody_soar",       "vic_brace",         48.0, 56.0, 78.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(25, 33, "xbody_impact",     "vic_xbody_caught",  74.0, 18.0, 82.0, 8.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(34, 39, "xbody_roll_cover", "vic_xbody_flatten", 82.0,  0.0, 86.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(40, 43, "idle",             "down",               0.0,  0.0, 86.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
    ),
)

# Move 30: Frog Splash / Five-Star Diving Splash (50 ticks / 833 ms, peak z=134, impact t=32, bounce t=36)
FROG_SPLASH_SPEC = PairedMoveSpec(
    move_id="FROG SPLASH",
    input_btn="B",
    end_tick=50,
    primary_impact_tick=32,
    secondary_landing_tick=36,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((3, "dive_whoosh"), (32, "slam_finisher"), (36, "bounce")),
    poses=(
        TickPoseRow(0,  10, "frog_launch",      "down",               18.0, 126.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(11, 15, "frog_tuck",        "down",               42.0, 134.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(16, 20, "frog_apex_spread", "down",               50.0, 134.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(21, 31, "frog_extend",      "down",               68.0,  54.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, 0.0),
        TickPoseRow(32, 35, "frog_impact",      "vic_frog_flattened", 76.0,   4.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(36, 38, "frog_bounce",      "vic_mat_bounce",     70.0,  14.0, 76.0, 6.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(39, 40, "frog_rib_clutch",  "vic_mat_bounce",     66.0,   6.0, 76.0, 2.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(41, 46, "getup_knee",       "down",               38.0,   0.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(47, 49, "idle",             "down",                0.0,   0.0, 76.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 06 pose key when `<id>_pack06_aerial_v2.png` is absent
PACK06_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    # Move 26: CORNER 10-PUNCH
    "c10_climb": ("climb_l", "lift", "grapple", "idle"),
    "c10_wind": ("climb_r", "taunt", "punch", "idle"),
    "c10_punch": ("punch", "haymaker", "idle"),
    "c10_punch_alt": ("punch_cross", "punch", "idle"),
    "c10_fist_pump": ("taunt", "lift", "idle"),
    "c10_hop_off": ("dive_launch", "getup_knee", "idle"),
    "vic_c10_hit_1": ("corner_stun", "hit", "idle"),
    "vic_c10_hit_2": ("corner_stun", "hit", "idle"),
    "vic_c10_slump": ("corner_stun", "dizzy", "hit", "idle"),
    # Move 27: STINGER SPLASH / CORNER AVALANCHE
    "csplash_leap": ("dive_launch", "dive_apex", "run", "idle"),
    "csplash_impact": ("dive_apex", "dive_drop", "clothesline", "idle"),
    "csplash_land": ("getup_knee", "scoop_crouch", "idle"),
    "csplash_backpedal": ("idle", "walk"),
    "cavalanche_charge": ("run", "clothesline", "idle"),
    "cavalanche_crush": ("clothesline", "slam_drive", "idle"),
    "vic_csplash_squash": ("corner_stun", "gut_hit", "hit", "idle"),
    "vic_csplash_rebound": ("hit_stagger", "corner_stun", "hit", "idle"),
    # Move 28: SUPERPLEX
    "splex_hoist": ("grapple_lock", "lift", "grapple", "idle"),
    "splex_step_up": ("climb_l", "lift", "idle"),
    "splex_lock_top": ("climb_r", "suplex_hold", "lift", "idle"),
    "splex_arc_1": ("suplex_bridge", "fall", "idle"),
    "splex_arc_2": ("fall", "down", "idle"),
    "splex_impact": ("down", "fall", "idle"),
    "vic_splex_perch": ("corner_stun", "top_rope_ready", "idle"),
    "vic_splex_dazed_top": ("corner_stun", "dizzy", "idle"),
    "vic_splex_lock_top": ("corner_stun", "vic_facelocked", "idle"),
    "vic_splex_inv_1": ("vic_suplex_vert", "fall", "idle"),
    "vic_splex_inv_2": ("fall", "vic_overhead_flat", "idle"),
    "vic_splex_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    # Move 29: FLYING CROSSBODY
    "xbody_launch": ("dive_launch", "dive_apex", "idle"),
    "xbody_soar": ("dive_apex", "dive_drop", "fall", "idle"),
    "xbody_impact": ("dive_drop", "down", "idle"),
    "xbody_roll_cover": ("pin_cover", "getup_knee", "idle"),
    "vic_brace": ("block", "hit", "idle"),
    "vic_xbody_caught": ("fall", "hit", "idle"),
    "vic_xbody_flatten": ("down", "vic_mat_bounce", "idle"),
    # Move 30: FROG SPLASH
    "frog_launch": ("dive_launch", "lift", "idle"),
    "frog_tuck": ("dive_apex", "dive_launch", "idle"),
    "frog_apex_spread": ("dive_apex", "dive_drop", "idle"),
    "frog_extend": ("dive_drop", "dive_apex", "idle"),
    "frog_impact": ("down", "dive_drop", "idle"),
    "frog_bounce": ("getup_elbow", "getup_knee", "down", "idle"),
    "frog_rib_clutch": ("getup_knee", "getup_elbow", "idle"),
    "vic_frog_flattened": ("vic_mat_bounce", "down", "idle"),
}

# =============================================================================
#  PACK 07 — HEEL DIRTY TACTICS & TAG TEAM DOUBLE TEAMS (60 Hz Synchronized Specs!)
#  LOW BLOW (34t/16) | EYE RAKE v2 (36t/17 -> hit!) | HAIR-PULL MAT SLAM (44t/22)
#  DOUBLE CLOTHESLINE (46t/22, 3-actor) | HART ATTACK (74t/42, 3-actor tag finisher)
# =============================================================================

# Move 31: Low Blow (34 ticks / 567 ms, impact t=16, is_foul=True -> Ref 2-strike DQ!)
LOW_BLOW_SPEC = PairedMoveSpec(
    move_id="LOW BLOW",
    input_btn="X",
    end_tick=34,
    primary_impact_tick=16,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((16, "punch_3"),),
    poses=(
        TickPoseRow(0,  4,  "lblow_ref_peek",   "grapple_lock",      0.0, 0.0, 18.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 2.0, -2.0),
        TickPoseRow(5,  8,  "lblow_drop",       "grapple_lock",      4.0, 0.0, 18.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 2.0, -2.0),
        TickPoseRow(9,  15, "lblow_strike",     "grapple_lock",      8.0, 0.0, 18.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 2.0, -2.0),
        TickPoseRow(16, 20, "lblow_strike",     "vic_lblow_jolt",   10.0, 0.0, 20.0, 6.0, False, True, None, (0.0, 0.0), True, False, "none", 2.0, -2.0),
        TickPoseRow(21, 26, "lblow_smirk",      "vic_lblow_kneel",   6.0, 0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 2.0, -2.0),
        TickPoseRow(27, 30, "lblow_dust_hands", "vic_lblow_crumple", 2.0, 0.0, 24.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0,  0.0),
        TickPoseRow(31, 33, "idle",             "down",              0.0, 0.0, 24.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0,  0.0),
    ),
)

# Move 32: Eye Poke / Eye Rake v2 Upgrade (36 ticks / 600 ms, impact t=17; MUST end idle / hit!)
EYE_RAKE_V2_SPEC = PairedMoveSpec(
    move_id="EYE RAKE",
    input_btn="X",
    end_tick=36,
    primary_impact_tick=17,
    secondary_landing_tick=None,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="hit",
    sfx_ticks=((12, "whiff"), (17, "punch_1")),
    poses=(
        TickPoseRow(0,  8,  "erake_wind",      "grapple_lock",     0.0, 0.0, 18.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(9,  16, "erake_swipe",     "grapple_lock",     6.0, 0.0, 18.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(17, 21, "erake_swipe",     "vic_erake_flinch", 8.0, 0.0, 22.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(22, 26, "erake_laugh",     "vic_blinded_1",    4.0, 0.0, 30.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(27, 29, "erake_ref_plead", "vic_blinded_2",    2.0, 0.0, 34.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(30, 31, "erake_ref_plead", "vic_blinded_grope",2.0, 0.0, 36.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
        TickPoseRow(32, 35, "idle",            "hit_stagger",      0.0, 0.0, 38.0, 0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, 0.0),
    ),
)

# Move 33: Back Rake & Hair-Pull Mat Slam (44 ticks / 733 ms, impact t=22, bounce t=28)
HAIR_PULL_MAT_SLAM_SPEC = PairedMoveSpec(
    move_id="HAIR-PULL MAT SLAM",
    input_btn="B",
    end_tick=44,
    primary_impact_tick=22,
    secondary_landing_tick=28,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "grab"), (16, "whiff"), (22, "slam"), (28, "bounce")),
    poses=(
        TickPoseRow(0,  5,  "hairslam_back_rake", "hit_stagger",       0.0, 0.0,  16.0,  0.0, False, False, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(6,  9,  "hairslam_grab",      "vic_hair_yank",     2.0, 0.0,  16.0,  0.0, False, False, None, (0.0, 0.0), True, False, "collar", 2.0, -2.0),
        TickPoseRow(10, 21, "hairslam_whip",      "vic_hair_arc",      6.0, 0.0, -18.0, 22.0, False, False, None, (0.0, 0.0), True, True,  "collar", 2.0, -2.0),
        TickPoseRow(22, 27, "hairslam_finish",    "vic_hair_mat_slap", 8.0, 0.0, -42.0,  0.0, False, True,  None, (0.0, 0.0), True, False, "none",   2.0, -2.0),
        TickPoseRow(28, 34, "hairslam_strut",     "vic_mat_bounce",    4.0, 0.0, -44.0,  5.0, False, True,  None, (0.0, 0.0), True, False, "none",   0.0,  0.0),
        TickPoseRow(35, 43, "idle",               "down",              0.0, 0.0, -44.0,  0.0, False, True,  None, (0.0, 0.0), True, False, "none",   0.0,  0.0),
    ),
)

# Move 34: Double Clothesline (46 ticks / 767 ms, impact t=22, bounce t=28; 3-actor Tag Double-Team!)
DOUBLE_CLOTHESLINE_SPEC = PairedMoveSpec(
    move_id="DOUBLE CLOTHESLINE",
    input_btn="A",
    end_tick=46,
    primary_impact_tick=22,
    secondary_landing_tick=28,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "tag_slap"), (22, "slam_heavy"), (22, "punch_3"), (28, "bounce")),
    poses=(
        TickPoseRow(0,  10, "dt_sync_prep",   "vic_dt_trapped",   0.0, 0.0, 28.0,  0.0, False, True, None, (0.0, 0.0), True, False, "none", -10.0, 0.0),
        TickPoseRow(11, 21, "lariat_extend",  "vic_dt_trapped",  16.0, 0.0, 28.0,  0.0, False, True, None, (0.0, 0.0), True, False, "none", -10.0, 0.0),
        TickPoseRow(22, 27, "lariat_extend",  "vic_lariat_flip", 22.0, 0.0, 48.0, 22.0, False, True, None, (0.0, 0.0), True, True,  "none", -10.0, 0.0),
        TickPoseRow(28, 35, "dt_double_flex", "vic_dt_launch",   14.0, 0.0, 74.0,  8.0, False, True, None, (0.0, 0.0), True, False, "none",  -6.0, 0.0),
        TickPoseRow(36, 41, "idle",           "fall",             4.0, 0.0, 82.0,  2.0, False, True, None, (0.0, 0.0), True, False, "none",  -2.0, 0.0),
        TickPoseRow(42, 45, "idle",           "down",             0.0, 0.0, 84.0,  0.0, False, True, None, (0.0, 0.0), True, False, "none",   0.0, 0.0),
    ),
)

# Move 35: Hart Attack / Doomsday Clothesline (74 ticks / 1,233 ms, impact t=42, bounce t=49; 3-actor Tag Finisher!)
HART_ATTACK_SPEC = PairedMoveSpec(
    move_id="HART ATTACK",
    input_btn="X",
    end_tick=74,
    primary_impact_tick=42,
    secondary_landing_tick=49,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((6, "grab"), (34, "dive_whoosh"), (42, "slam_finisher"), (49, "bounce")),
    poses=(
        TickPoseRow(0,  11, "run",              "vic_hart_held",     -28.0,  0.0,  26.0,  8.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, -2.0),
        TickPoseRow(12, 22, "run",              "vic_hart_held",     -56.0,  0.0,  26.0, 14.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, -2.0),
        TickPoseRow(23, 33, "hart_lariat_wind", "vic_hart_held",     -22.0,  0.0,  26.0, 14.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0, -2.0),
        TickPoseRow(34, 41, "hart_fly_lariat",  "vic_hart_held",      12.0, 34.0,  26.0, 14.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, -2.0),
        TickPoseRow(42, 44, "hart_hit",         "vic_hart_neck_snap", 26.0, 14.0,  16.0, 32.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, -2.0),
        TickPoseRow(45, 48, "hart_hit",         "vic_hart_whip_flip", 26.0,  6.0,   6.0, 36.0, False, True, None, (0.0, 0.0), True, True,  "none", 0.0, -2.0),
        TickPoseRow(49, 57, "hart_cover_ready", "vic_mat_bounce",     24.0,  0.0, -18.0, 10.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0,  0.0),
        TickPoseRow(58, 66, "getup_push",       "down",               10.0,  0.0, -22.0,  0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0,  0.0),
        TickPoseRow(67, 73, "idle",             "down",                0.0,  0.0, -22.0,  0.0, False, True, None, (0.0, 0.0), True, False, "none", 0.0,  0.0),
    ),
)


def evaluate_tag_partner_frame(move_name: str, tick: int) -> tuple[str, float, float, float, bool] | None:
    """Return 3rd-actor Apron Partner (pose, df, du, dl, same_facing_as_legal) for Tag Team Double-Teams."""
    if move_name == "DOUBLE CLOTHESLINE":
        if tick <= 5:
            return ("dt_apron_reach", -6.0, 4.0, 14.0, True)
        if tick <= 10:
            return ("dt_sync_prep", 4.0, 0.0, 10.0, True)
        if tick <= 27:
            return ("dt_twin_lariat", 22.0 if tick >= 22 else 16.0, 0.0, 10.0, True)
        if tick <= 35:
            return ("dt_step_back", -8.0, 0.0, 16.0, True)
        if tick <= 41:
            return ("dt_step_back", -22.0, 2.0, 22.0, True)
        return ("idle", -30.0, 0.0, 24.0, True)
    if move_name == "HART ATTACK":
        if tick <= 11:
            return ("hart_bearhug", 36.0, 0.0, 2.0, False)
        if tick <= 41:
            return ("hart_bearhug_lift", 36.0, 0.0, 2.0, False)
        if tick <= 48:
            return ("hart_release", 44.0, 0.0, 4.0, False)
        if tick <= 66:
            return ("hart_partner_exit", 24.0 if tick <= 57 else 4.0, 2.0 if tick > 57 else 0.0, 14.0 if tick <= 57 else 22.0, False)
        return ("idle", -12.0, 0.0, 24.0, False)
    return None


# Graceful missing-sheet fallback chain for every Pack 07 pose key when `<id>_pack07_heel_tag_v2.png` is absent
PACK07_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    # Move 31: LOW BLOW
    "lblow_drop": ("getup_knee", "scoop_crouch", "idle"),
    "lblow_strike": ("punch", "haymaker", "idle"),
    "lblow_smirk": ("taunt", "idle"),
    "lblow_mule_kick": ("kick", "punch", "idle"),
    "lblow_dust_hands": ("idle", "taunt"),
    "lblow_ref_peek": ("grapple_lock", "idle"),
    "vic_lblow_jolt": ("hit_stagger", "gut_hit", "hit", "idle"),
    "vic_lblow_kneel": ("getup_knee", "gut_hit", "down", "idle"),
    "vic_lblow_crumple": ("down", "fall", "idle"),
    # Move 32: EYE RAKE v2
    "erake_wind": ("eye_rake_wind", "grapple_lock", "grapple", "idle"),
    "erake_swipe": ("eye_rake_swipe", "punch", "grapple", "idle"),
    "erake_laugh": ("taunt", "idle"),
    "erake_thumb_jab": ("eye_rake_swipe", "punch", "idle"),
    "erake_ref_plead": ("idle", "taunt"),
    "vic_erake_flinch": ("vic_blinded", "hit_stagger", "hit", "idle"),
    "vic_blinded_1": ("vic_blinded", "hit_stagger", "hit", "idle"),
    "vic_blinded_2": ("vic_blinded", "hit_stagger", "hit", "idle"),
    "vic_blinded_grope": ("vic_blinded", "hit_stagger", "hit", "idle"),
    # Move 33: HAIR-PULL MAT SLAM
    "hairslam_grab": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "hairslam_whip": ("whip_hurl", "grapple_waistlock", "slam_drive", "idle"),
    "hairslam_finish": ("idle", "slam_drive"),
    "hairslam_back_rake": ("punch", "chop_contact", "grapple", "idle"),
    "hairslam_strut": ("taunt", "idle"),
    "vic_hair_yank": ("hit_stagger", "hit", "idle"),
    "vic_hair_arc": ("fall", "hit", "idle"),
    "vic_hair_mat_slap": ("vic_mat_bounce", "down", "fall", "idle"),
    # Move 34: DOUBLE CLOTHESLINE
    "dt_sync_prep": ("run", "clothesline", "idle"),
    "dt_twin_lariat": ("lariat_extend", "clothesline", "punch", "idle"),
    "dt_step_back": ("idle", "walk"),
    "dt_apron_reach": ("run", "walk", "idle"),
    "dt_double_flex": ("taunt", "idle"),
    "vic_dt_trapped": ("hit_stagger", "grapple_lock", "idle"),
    "vic_dt_launch": ("vic_lariat_flip", "fall", "down", "idle"),
    # Move 35: HART ATTACK
    "hart_bearhug": ("grapple_waistlock", "grapple_lock", "grapple", "idle"),
    "hart_bearhug_lift": ("grapple_waistlock", "overhead_hold", "lift", "idle"),
    "hart_lariat_wind": ("run", "lariat_prep", "idle"),
    "hart_fly_lariat": ("lariat_extend", "clothesline", "dive_apex", "idle"),
    "hart_hit": ("lariat_extend", "clothesline", "punch", "idle"),
    "hart_release": ("idle", "taunt"),
    "hart_cover_ready": ("getup_knee", "pin_cover", "idle"),
    "hart_partner_exit": ("idle", "walk"),
    "vic_hart_held": ("hit_stagger", "grapple_lock", "hit", "idle"),
    "vic_hart_neck_snap": ("vic_lariat_whip", "vic_lariat_flip", "fall", "idle"),
    "vic_hart_whip_flip": ("vic_lariat_flip", "fall", "down", "idle"),
}

# =============================================================================
#  PACK 08 — FLAGSHIP FINISHERS & PPV SPECTACLES (MOVES 36-40)
#  36. CHOKESLAM (76t) | 37. TOMBSTONE PILEDRIVER (84t)
#  38. STONE COLD STUNNER v2 (64t) | 39. SWEET CHIN MUSIC v2 (58t)
#  40. DIAMOND CUTTER v2 (54t, down_prone!)
# =============================================================================

# Move 36: Chokeslam (76 ticks / 1,267 ms, peak vic_u=112, impact t=46, bounce t=50)
CHOKESLAM_SPEC = PairedMoveSpec(
    move_id="CHOKESLAM",
    input_btn="B",
    end_tick=76,
    primary_impact_tick=46,
    secondary_landing_tick=50,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((6, "grab"), (24, "crowd_ooh"), (28, "lift"), (46, "slam_finisher"), (50, "bounce")),
    poses=(
        TickPoseRow(0,  14, "cslam_grab",     "vic_cslam_choked",  0.0, 0.0, 26.0,   0.0, True, False, None, (0.0, 0.0), True, False, "collar"),
        TickPoseRow(15, 22, "cslam_glare",    "vic_cslam_kick",    0.0, 0.0, 26.0,  12.0, True, False, None, (0.0, 0.0), True, False, "collar"),
        TickPoseRow(23, 31, "cslam_lift_mid", "vic_cslam_air_1",   2.0, 0.0, 22.0,  68.0, True, False, None, (0.0, 0.0), True, False, "overhead"),
        TickPoseRow(32, 40, "cslam_apex",     "vic_cslam_apex",    4.0, 0.0, 20.0, 112.0, True, False, None, (0.0, 0.0), True, False, "overhead"),
        TickPoseRow(41, 45, "cslam_drive",    "vic_cslam_desc",   10.0, 0.0, 32.0,  48.0, True, False, None, (0.0, 0.0), True, True,  "none"),
        TickPoseRow(46, 49, "cslam_impact",   "vic_cslam_impact", 14.0, 0.0, 38.0,   0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(50, 57, "cslam_impact",   "vic_mat_bounce",   14.0, 0.0, 40.0,  10.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(58, 67, "cslam_stand",    "down",              6.0, 0.0, 42.0,   0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(68, 75, "idle",           "down",              0.0, 0.0, 42.0,   0.0, True, False, None, (0.0, 0.0), True, False, "none"),
    ),
)

# Move 37: Tombstone Piledriver (84 ticks / 1,400 ms, impact t=46, bounce t=52; distinct from 72t seated PILEDRIVER!)
TOMBSTONE_PILEDRIVER_SPEC = PairedMoveSpec(
    move_id="TOMBSTONE PILEDRIVER",
    input_btn="X",
    end_tick=84,
    primary_impact_tick=46,
    secondary_landing_tick=52,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((6, "grab"), (18, "lift"), (28, "crowd_ooh"), (46, "slam_finisher"), (52, "bounce")),
    poses=(
        TickPoseRow(0,  11, "tomb_scoop",        "vic_tomb_flip_1",   0.0,  0.0, 18.0, 22.0, True, False, None, (0.0, 0.0), True, False, "waist"),
        TickPoseRow(12, 22, "tomb_invert",       "vic_tomb_flip_2",   0.0,  0.0, 14.0, 44.0, True, False, None, (0.0, 0.0), True, False, "waist"),
        TickPoseRow(23, 38, "tomb_hold_tall",    "vic_tomb_inverted", 0.0,  0.0, 12.0, 48.0, True, False, None, (0.0, 0.0), True, False, "waist"),
        TickPoseRow(39, 45, "tomb_jump",         "vic_tomb_drop",     0.0, 12.0, 12.0, 26.0, True, False, None, (0.0, 0.0), True, True,  "waist"),
        TickPoseRow(46, 51, "tomb_kneel_impact", "vic_tomb_spike",    0.0,  0.0, 12.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(52, 59, "tomb_kneel_impact", "vic_tomb_collapse", 0.0,  0.0, 20.0,  6.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(60, 73, "tomb_release",      "down",              0.0,  0.0, 26.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(74, 83, "idle",              "down",              0.0,  0.0, 26.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
    ),
)

# Move 38: Stone Cold Stunner v2 (64 ticks / 1,067 ms, gut-kick t=8 [1.0 dmg], jawbreaker t=34 [9.5 dmg], bounce t=46)
STONE_COLD_STUNNER_V2_SPEC = PairedMoveSpec(
    move_id="STONE COLD STUNNER",
    input_btn="FIN",
    end_tick=64,
    primary_impact_tick=34,
    secondary_landing_tick=46,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((8, "kick"), (18, "grab"), (34, "slam_finisher"), (46, "bounce")),
    multi_impact_ticks=((8, 1.0, "kick", "torso"),),
    poses=(
        TickPoseRow(0,   5, "stun_kick",       "hit_stagger",      0.0,  0.0,  30.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(6,  11, "stun_kick",       "vic_gut_fold",     4.0,  0.0,  32.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(12, 17, "stun_pivot_lock", "vic_stun_hooked", 16.0,  0.0,  22.0,  0.0, True, True,  None, (0.0, 0.0), True, False, "facelock"),
        TickPoseRow(18, 23, "stun_pivot_lock", "vic_stun_hooked", 16.0,  0.0,  22.0,  0.0, True, True,  None, (0.0, 0.0), True, False, "facelock"),
        TickPoseRow(24, 33, "stun_drop",       "vic_stun_snap",   18.0, 10.0,  14.0, 12.0, True, True,  None, (0.0, 0.0), True, False, "facelock"),
        TickPoseRow(34, 39, "stun_sit_impact", "vic_stun_snap",   18.0,  0.0,  14.0, 18.0, True, True,  None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(40, 45, "stun_sit_recoil", "vic_stun_launch", 14.0,  0.0, -22.0, 52.0, True, True,  None, (0.0, 0.0), True, True,  "none"),
        TickPoseRow(46, 55, "getup_push",      "vic_mat_bounce",   6.0,  0.0, -56.0,  8.0, True, True,  None, (0.0, 0.0), True, True,  "none"),
        TickPoseRow(56, 63, "idle",            "down",             0.0,  0.0, -64.0,  0.0, True, True,  None, (0.0, 0.0), True, False, "none"),
    ),
)

# Move 39: Sweet Chin Music v2 (58 ticks / 967 ms, stomps t=4/12, superkick impact t=28, mat collapse t=44)
SWEET_CHIN_MUSIC_V2_SPEC = PairedMoveSpec(
    move_id="SWEET CHIN MUSIC",
    input_btn="FIN",
    end_tick=58,
    primary_impact_tick=28,
    secondary_landing_tick=44,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down",
    sfx_ticks=((4, "stomp_mat"), (12, "stomp_mat"), (24, "whiff"), (28, "superkick"), (44, "mat")),
    poses=(
        TickPoseRow(0,   2, "scm_stomp_1",     "dizzy_sway_l",       0.0, 0.0, 46.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(3,   8, "scm_stomp_2",     "dizzy_sway_l",       0.0, 0.0, 46.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(9,  10, "scm_stomp_1",     "dizzy_sway_l",       0.0, 0.0, 46.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(11, 16, "scm_stomp_2",     "dizzy_sway_l",       0.0, 0.0, 46.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(17, 27, "scm_step_turn",   "hit_stagger",        8.0, 0.0, 46.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(28, 33, "scm_kick_extend", "vic_scm_chin_snap", 12.0, 0.0, 52.0,  6.0, True, False, None, (0.0, 0.0), True, True,  "none"),
        TickPoseRow(34, 43, "scm_follow",      "vic_scm_limp_air",  10.0, 0.0, 82.0, 14.0, True, False, None, (0.0, 0.0), True, True,  "none"),
        TickPoseRow(44, 47, "scm_follow",      "vic_mat_bounce",     4.0, 0.0, 94.0,  4.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(48, 57, "idle",            "down",               0.0, 0.0, 96.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
    ),
)

# Move 40: Diamond Cutter v2 (54 ticks / 900 ms, leap t=4, catch t=13, faceplant t=32, bounce t=38 -> FACE-DOWN PRONE!)
DIAMOND_CUTTER_V2_SPEC = PairedMoveSpec(
    move_id="DIAMOND CUTTER",
    input_btn="FIN",
    end_tick=54,
    primary_impact_tick=32,
    secondary_landing_tick=38,
    defender_release_tick=None,
    attacker_end_state="idle",
    defender_end_state="down_prone",
    sfx_ticks=((4, "dive_whoosh"), (13, "grab"), (32, "slam_finisher"), (38, "bounce")),
    poses=(
        TickPoseRow(0,  12, "cut_leap",        "hit_stagger",       16.0, 42.0, 36.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(13, 18, "cut_catch_air",   "vic_cut_yanked",    24.0, 34.0, 36.0, 22.0, True, True,  None, (0.0, 0.0), True, True,  "facelock"),
        TickPoseRow(19, 31, "cut_descend",     "vic_cut_descend",   28.0, 14.0, 42.0, 12.0, True, True,  None, (0.0, 0.0), True, True,  "facelock"),
        TickPoseRow(32, 37, "cut_impact_back", "vic_cut_faceplant", 30.0,  0.0, 46.0,  0.0, True, True,  None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(38, 43, "getup_push",      "cg_vic_f5_impact",  14.0,  0.0, 48.0,  8.0, True, False, None, (0.0, 0.0), True, False, "none"),
        TickPoseRow(44, 53, "idle",            "cg_vic_f5_prone",    0.0,  0.0, 48.0,  0.0, True, False, None, (0.0, 0.0), True, False, "none"),
    ),
)

# Graceful missing-sheet fallback chain for every Pack 08 pose key (44 active cells + 7 Diamond Cutter keys)
PACK08_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    # Move 36: CHOKESLAM (13 keys)
    "cslam_grab": ("grapple_lock", "grapple", "idle"),
    "cslam_glare": ("grapple_lock", "taunt", "idle"),
    "cslam_lift_mid": ("fin_01", "overhead_hold", "lift", "idle"),
    "cslam_apex": ("fin_02", "overhead_hold", "lift", "idle"),
    "cslam_drive": ("fin_03", "slam_drive", "idle"),
    "cslam_impact": ("getup_knee", "slam_drive", "idle"),
    "cslam_stand": ("taunt", "idle"),
    "vic_cslam_choked": ("hit_stagger", "vic_choked", "hit", "idle"),
    "vic_cslam_kick": ("fall", "hit", "idle"),
    "vic_cslam_air_1": ("fall", "vic_cradled", "idle"),
    "vic_cslam_apex": ("fall", "vic_overhead_flat", "idle"),
    "vic_cslam_desc": ("fall", "vic_overhead_flat", "idle"),
    "vic_cslam_impact": ("vic_mat_bounce", "down", "fall", "idle"),
    # Move 37: TOMBSTONE PILEDRIVER (13 keys)
    "tomb_scoop": ("grapple_waistlock", "scoop_crouch", "grapple", "idle"),
    "tomb_invert": ("fin_04", "cradle_lift", "lift", "idle"),
    "tomb_hold_tall": ("fin_05", "suplex_hold", "overhead_hold", "idle"),
    "tomb_jump": ("fin_05", "suplex_hold", "overhead_hold", "idle"),
    "tomb_kneel_impact": ("fin_06", "piledriver_sit", "getup_knee", "idle"),
    "tomb_release": ("getup_knee", "scoop_crouch", "idle"),
    "tomb_pin_cross": ("pin_cover", "getup_knee", "idle"),
    "vic_tomb_flip_1": ("fall", "vic_suplex_vert", "idle"),
    "vic_tomb_flip_2": ("fall", "vic_suplex_vert", "idle"),
    "vic_tomb_inverted": ("fall", "vic_suplex_vert", "idle"),
    "vic_tomb_drop": ("fall", "vic_suplex_vert", "idle"),
    "vic_tomb_spike": ("vic_mat_bounce", "down", "fall", "idle"),
    "vic_tomb_collapse": ("down", "vic_mat_bounce", "fall", "idle"),
    # Move 38: STONE COLD STUNNER (10 keys)
    "stun_kick": ("kick", "fin_00", "idle"),
    "stun_pivot_lock": ("fin_07", "facelock", "grapple_lock", "idle"),
    "stun_drop": ("fin_08", "piledriver_sit", "down", "idle"),
    "stun_sit_impact": ("fin_09", "piledriver_sit", "down", "idle"),
    "stun_sit_recoil": ("getup_push", "fin_11", "idle"),
    "vic_gut_fold": ("gut_hit", "hit_stagger", "hit", "idle"),
    "vic_stun_hooked": ("vic_facelocked", "hit_stagger", "hit", "idle"),
    "vic_stun_snap": ("fall", "gut_hit", "hit", "idle"),
    "vic_stun_launch": ("fall", "vic_suplex_vert", "hit", "idle"),
    "vic_stun_flip": ("vic_mat_bounce", "fall", "down", "idle"),
    # Move 39: SWEET CHIN MUSIC (8 keys)
    "scm_stomp_1": ("taunt", "fin_01", "idle"),
    "scm_stomp_2": ("idle", "fin_02", "taunt"),
    "scm_step_turn": ("fin_10", "kick", "idle"),
    "scm_kick_extend": ("fin_11", "kick", "idle"),
    "scm_follow": ("fin_11", "kick", "idle"),
    "scm_exhaust_drop": ("getup_knee", "getup_push", "idle"),
    "vic_scm_chin_snap": ("hit_stagger", "hit", "idle"),
    "vic_scm_limp_air": ("fall", "vic_cradled", "down", "idle"),
    # Move 40: DIAMOND CUTTER (7 keys mapped to shipped dive/fin/cg_vic_f5 poses)
    "cut_leap": ("dive_apex", "dive", "fin_08", "idle"),
    "cut_catch_air": ("fin_12", "fin_08", "facelock", "idle"),
    "cut_descend": ("fin_13", "fin_10", "fall", "idle"),
    "cut_impact_back": ("down", "fin_11", "getup_push", "idle"),
    "vic_cut_yanked": ("hit_stagger", "vic_facelocked", "hit", "idle"),
    "vic_cut_descend": ("fall", "vic_suplex_vert", "idle"),
    "vic_cut_faceplant": ("cg_vic_f5_impact", "vic_mat_bounce", "down", "idle"),
}

PACK_V2_POSE_FALLBACKS: dict[str, tuple[str, ...]] = {
    **PACK01_POSE_FALLBACKS,
    **PACK02_POSE_FALLBACKS,
    **PACK03_POSE_FALLBACKS,
    **PACK04_POSE_FALLBACKS,
    **PACK05_POSE_FALLBACKS,
    **PACK06_POSE_FALLBACKS,
    **PACK07_POSE_FALLBACKS,
    **PACK08_POSE_FALLBACKS,
}

PAIRED_MOVE_SPECS: dict[str, PairedMoveSpec] = {
    "BODY SLAM": BODY_SLAM_SPEC,
    "BACKBREAKER": BACKBREAKER_SPEC,
    "DDT": DDT_SPEC,
    "IRISH WHIP": IRISH_WHIP_SPEC,
    "VERTICAL SUPLEX": VERTICAL_SUPLEX_SPEC,
    "PILEDRIVER": PILEDRIVER_SPEC,
    "HEADBUTT": HEADBUTT_SPEC,
    "POWERBOMB": POWERBOMB_SPEC,
    "SPINEBUSTER": SPINEBUSTER_SPEC,
    "SWINGING NECKBREAKER": SWINGING_NECKBREAKER_SPEC,
    "RAZOR'S EDGE": RAZORS_EDGE_SPEC,
    "SPEAR": SPEAR_SPEC,
    "F5": F5_SPEC,
    "SNAPMARE": SNAPMARE_SPEC,
    "ARM DRAG": ARM_DRAG_SPEC,
    "HIP TOSS": HIP_TOSS_V2_SPEC,
    "RUNNING BULLDOG": RUNNING_BULLDOG_SPEC,
    "LOU THESZ PRESS": LOU_THESZ_PRESS_SPEC,
    "SCOOP POWERSLAM": SCOOP_POWERSLAM_SPEC,
    "SIDEWALK SLAM": SIDEWALK_SLAM_SPEC,
    "SAMOAN DROP": SAMOAN_DROP_SPEC,
    "SNAP SUPLEX": SNAP_SUPLEX_SPEC,
    "ATOMIC DROP": ATOMIC_DROP_V2_SPEC,
    "GERMAN SUPLEX": GERMAN_SUPLEX_SPEC,
    "BELLY-TO-BELLY SUPLEX": BELLY_TO_BELLY_SUPLEX_SPEC,
    "BACK DROP": BACK_DROP_V2_SPEC,
    "RUSSIAN LEG SWEEP": RUSSIAN_LEG_SWEEP_SPEC,
    "FULL NELSON SLAM": FULL_NELSON_SLAM_SPEC,
    "LEG DROP": LEG_DROP_SPEC,
    "FIST DROP": FIST_DROP_SPEC,
    "BOSTON CRAB": BOSTON_CRAB_SPEC,
    "CAMEL CLUTCH": CAMEL_CLUTCH_SPEC,
    "ABDOMINAL STRETCH": ABDOMINAL_STRETCH_SPEC,
    "CORNER 10-PUNCH": CORNER_10_PUNCH_SPEC,
    "STINGER SPLASH": STINGER_SPLASH_SPEC,
    "SUPERPLEX": SUPERPLEX_SPEC,
    "FLYING CROSSBODY": FLYING_CROSSBODY_SPEC,
    "FROG SPLASH": FROG_SPLASH_SPEC,
    "LOW BLOW": LOW_BLOW_SPEC,
    "EYE RAKE": EYE_RAKE_V2_SPEC,
    "HAIR-PULL MAT SLAM": HAIR_PULL_MAT_SLAM_SPEC,
    "DOUBLE CLOTHESLINE": DOUBLE_CLOTHESLINE_SPEC,
    "HART ATTACK": HART_ATTACK_SPEC,
    "CHOKESLAM": CHOKESLAM_SPEC,
    "TOMBSTONE PILEDRIVER": TOMBSTONE_PILEDRIVER_SPEC,
    "STONE COLD STUNNER": STONE_COLD_STUNNER_V2_SPEC,
    "SWEET CHIN MUSIC": SWEET_CHIN_MUSIC_V2_SPEC,
    "DIAMOND CUTTER": DIAMOND_CUTTER_V2_SPEC,
}


def has_tick_move_spec(move_name: str) -> bool:
    return move_name in PAIRED_MOVE_SPECS


def get_tick_move_spec(move_name: str) -> PairedMoveSpec | None:
    return PAIRED_MOVE_SPECS.get(move_name)


def _lookup_anchor_local(
    anims: dict | None,
    pose: str,
    facing: str,
    anchor_key: str,
) -> tuple[float, float] | None:
    """Return anchor position in local world units relative to sprite ground foot origin (+F forward, +U up).

    Native sprite pixels are 640x360 (1 native px == 2.0 world units in 1280x720).
    """
    if not anims:
        return None
    anc_map = anims.get("_fg_anchors")
    if not isinstance(anc_map, dict):
        return None
    pose_anc = anc_map.get(pose)
    if not isinstance(pose_anc, dict):
        return None
    pt = pose_anc.get(anchor_key)
    if pt is None:
        return None
    return float(pt[0]) * 2.0, float(pt[1]) * 2.0


def evaluate_tick_move_frame(
    move_name: str,
    tick: int,
    *,
    atk_h_scale: float = 1.0,
    vic_h_scale: float = 1.0,
    atk_anims: dict | None = None,
    vic_anims: dict | None = None,
    atk_facing: str = "R",
) -> tuple[MoveFrameState, TickPoseRow, tuple[float, float] | None]:
    """Evaluate exact 60 Hz tick pose pair with real native-pixel contact-anchor alignment!

    Returns `(MoveFrameState, TickPoseRow, grip_local_fu)`.
    """
    spec = PAIRED_MOVE_SPECS[move_name]
    row = spec.row_at_tick(tick)
    ahs = max(0.88, min(1.16, atk_h_scale))
    vhs = max(0.88, min(1.16, vic_h_scale))

    atk_dx = row.atk_f * ahs
    atk_z = max(0.0, row.atk_u * ahs)
    vic_dx = row.vic_f * ((ahs + vhs) * 0.5)
    vic_z = max(0.0, row.vic_u * ahs)
    grip_dx = (atk_dx + vic_dx) * 0.5
    grip_z = max(vic_z + 18.0, 56.0)
    grip_fu: tuple[float, float] | None = None

    # Anchor-to-anchor contact solving using real per-wrestler native pixel metadata!
    if row.contact is not None and row.defender_owned:
        atk_key, vic_key = row.contact
        a_loc = _lookup_anchor_local(atk_anims, row.atk_pose, atk_facing, atk_key)
        v_loc = _lookup_anchor_local(vic_anims, row.vic_pose, atk_facing, vic_key)
        if a_loc is not None and v_loc is not None:
            af_world = atk_dx + a_loc[0]
            au_world = atk_z + a_loc[1]
            v_sign = 1.0 if row.vic_same_facing else -1.0
            vic_dx = (af_world + row.contact_bias[0]) - v_sign * v_loc[0]
            # Grounded standing/setup poses (vic_u <= 0) keep boots firmly planted at Z=0 (ZERO early float!)
            if row.vic_u <= 0.0:
                vic_z = 0.0
            else:
                vic_z = max(0.0, (au_world + row.contact_bias[1]) - v_loc[1])
            grip_dx = af_world
            grip_z = max(0.0, au_world)
            grip_fu = (grip_dx, grip_z)
        elif row.vic_u > 0.0:
            vic_z = max(0.0, vic_z + (ahs - vhs) * 24.0)

    mf = MoveFrameState(
        atk_pose=row.atk_pose,
        atk_angle=0,          # Zero standing-sprite rotation — dedicated native art poses!
        atk_dx=atk_dx,
        atk_dy=row.atk_l,
        atk_z=atk_z,
        vic_pose=row.vic_pose,
        vic_angle=0,          # Zero standing-sprite rotation — dedicated native art poses!
        vic_dx=vic_dx,
        vic_dy=row.vic_l,
        vic_z=vic_z,
        vic_same_facing=row.vic_same_facing,
        atk_in_front=row.atk_in_front,
        vic_trail=row.trail,
        grip=row.grip,
        grip_dx=grip_dx,
        grip_z=grip_z,
    )
    return mf, row, grip_fu
