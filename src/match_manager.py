"""Multi-Wrestler Concurrent Interaction & Match Manager (Supports 2 to 6 Active Wrestlers!).

Phase 2 Architecture:
  - Interaction: Self-contained paired state (grapple, throw, pullup, pin, submission) between
    any two wrestlers, complete with Pure Timed Kick-Out / Submission Escape, Fighting Spirit 2.9 saves,
    Act-I Heavy Grapple Reversals, Irish Whip Reversals, and 3rd-Man Break-Ups!
  - MatchManager: Manages N concurrent Interactions simultaneously (e.g. 2-3 grapples at once in a
    6-man brawl or Royal Rumble!), routes per-wrestler button inputs, coordinates Referee focus,
    and tracks match victory, banners, ring-outs & camera punch.
"""

from __future__ import annotations

import math
import random
import pygame

from broadcast_ui import build_text_plate, headline_plate, text_plate, tracked
from ui_kit import THEME, slant_points
from sim_style import in_reach
import match_flow
import sim_grapple

from ai_brain import choose_ai_grapple_button, get_ai_profile
from animator import FloatingCallout, MotionTrail
from collision import check_throw_domino_hits, clamp_interaction_anchor
from collision_shapes import evaluate_grapple_contact
from combat_rules import (
    GRAPPLE_STALEMATE_MARGIN,
    HIT_STUN_HEAVY,
    HIT_STUN_RECOIL,
    MASH_MIN_TAP_INTERVAL,
    PACK05_MIDMATCH_SUBMISSIONS,
    PIN_COUNT_1_TIME,
    PIN_COUNT_2_TIME,
    PIN_COUNT_3_TIME,
    PIN_REF_MAX_DELAY,
    PIN_ROPE_BREAK_TIME,
    PIN_SPIRIT_TIME,
    TIMING_CONTEST_DURATION,
    TIMING_CURSOR_SPEED,
    TIMING_SYNC_GRACE,
    TIMING_TIE_TOLERANCE,
    check_heavy_lift_strain,
    apply_superplex_self_sell,
    can_chain_tombstone_pin,
    can_counter_runner_with_belly_to_belly,
    can_counter_runner_with_powerslam,
    can_execute_pack03_lift,
    can_hip_toss_target,
    can_trigger_cutter_outta_nowhere,
    can_use_arm_drag,
    can_use_chokeslam,
    can_use_german_suplex,
    can_use_lou_thesz_press,
    can_use_pack06_move,
    can_use_running_bulldog,
    can_use_snapmare,
    can_use_tombstone,
    compute_escape_window,
    evaluate_pack05_submission_tick,
    execute_hart_attack_resources,
    finisher_limb_zone,
    get_available_midmatch_submission,
    get_corner_splash_branch,
    get_german_suplex_variant,
    get_pack03_reversal_window_ticks,
    is_scm_exhausted,
    limb_finisher_stun_bonus,
    limb_submission_pressure,
    limb_zone_for_move,
    resolve_foul_impact,
    stamina_fatigue_mult,
    trait_skill_reversal_window,
    try_corner_double_team,
)
from grapple_moves_v2 import (
    BUTTON_PRIORITY,
    MoveSelectionSnapshot,
    REFERENCE_TICK_RATE,
    arbitrate_grapple_buttons,
    classify_damage_tier_label,
    evaluate_tag_partner_frame,
    evaluate_tick_move_frame,
    get_damage_tier_config,
    get_tick_move_spec,
    has_tick_move_spec,
    normalize_accumulated_damage,
)
from move_engine import MOVE_SFX_CUES, evaluate_move_frame, evaluate_submission_frame
from match_rules import MatchRules
from moves import MOVE_DEFS, resolve_grapple_move
from roster import ROSTER_BY_ID

WINDOW_W, WINDOW_H = 1280, 720

# Kinetic throw launch & sliding mat-bounce presets (bounce_vz, slide_vx) after move completion
THROW_BOUNCE_LAUNCH: dict[str, tuple[float, float]] = {
    "BODY SLAM": (235.0, 325.0),
    "HIP TOSS": (245.0, 360.0),
    "SNAPMARE": (175.0, 140.0),
    "ARM DRAG": (235.0, 320.0),
    "RUNNING BULLDOG": (225.0, 240.0),
    "LOU THESZ PRESS": (160.0, 110.0),
    "SCOOP POWERSLAM": (245.0, 290.0),
    "SIDEWALK SLAM": (235.0, 250.0),
    "SAMOAN DROP": (255.0, 310.0),
    "SNAP SUPLEX": (225.0, 265.0),
    "GERMAN SUPLEX": (245.0, 310.0),
    "BELLY-TO-BELLY SUPLEX": (255.0, 355.0),
    "BACK DROP": (245.0, 345.0),
    "RUSSIAN LEG SWEEP": (200.0, 175.0),
    "FULL NELSON SLAM": (245.0, 320.0),
    "CORNER 10-PUNCH": (175.0, 120.0),
    "STINGER SPLASH": (235.0, 260.0),
    "SUPERPLEX": (275.0, 360.0),
    "FLYING CROSSBODY": (225.0, 270.0),
    "FROG SPLASH": (240.0, 195.0),
    "LOW BLOW": (155.0, 80.0),
    "HAIR-PULL MAT SLAM": (205.0, 190.0),
    "DOUBLE CLOTHESLINE": (245.0, 320.0),
    "HART ATTACK": (265.0, 360.0),
    "CHOKESLAM": (265.0, 290.0),
    "TOMBSTONE PILEDRIVER": (235.0, 185.0),
    "SUPLEX": (230.0, 290.0),
    "PILEDRIVER": (205.0, 145.0),
    "GORILLA PRESS": (265.0, 390.0),
    "OUTSIDER'S EDGE": (265.0, 380.0),
    "JACKKNIFE POWERBOMB": (260.0, 365.0),
    "SYCHO POWERBOMB": (260.0, 365.0),
    "ATTITUDE ADJUSTMENT": (255.0, 355.0),
    "SWEET CHIN MUSIC": (225.0, 340.0),
    "ROCK BOTTOM": (240.0, 320.0),
    "STONE COLD STUNNER": (235.0, 310.0),
    "DIAMOND CUTTER": (225.0, 285.0),
    "SCORPION DEATH DROP": (220.0, 260.0),
    "SCISSOR KICK": (215.0, 280.0),
    "ATOMIC LEG DROP": (195.0, 165.0),
    "MACHO ELBOW DROP": (195.0, 165.0),
    "EARTHQUAKE SPLASH": (205.0, 155.0),
    "BANZAI DROP": (205.0, 145.0),
    "ISABEL'S EDGE": (245.0, 355.0),
    "SHAKE RATTLE & ROLL": (225.0, 265.0),
    "THE STROKE": (220.0, 260.0),
    "THE WRITE-OFF": (225.0, 285.0),
    "X-FACTOR": (235.0, 305.0),
    "ANVIL FLATTENER": (245.0, 325.0),
    "SHATTERED DREAMS": (225.0, 275.0),
    "BOSS MAN SLAM": (245.0, 330.0),
    "VOODOO SHOULDERBREAKER": (250.0, 345.0),
    "HOLLYWOOD LEG DROP": (195.0, 165.0),
    "GO TO SLEEP": (245.0, 340.0),
    "WHOOPIE CUSHION": (200.0, 160.0),
    "RUNNING POWERSLAM": (260.0, 370.0),
    "JACKHAMMER": (265.0, 380.0),
    "PEDIGREE": (235.0, 290.0),
    "GIANT ELBOW DROP": (210.0, 155.0),
}
DEFAULT_THROW_BOUNCE: tuple[float, float] = (225.0, 240.0)


# WRC5.1: how much damage lowers a CPU's chance to kick out (CLASSIC 0.82; the slower METHODICAL feel
# kicks out more, so its matches build longer)
CPU_KICKOUT_DMG_WEIGHT: float = 0.45


def _set_impact_weight(sfx, w) -> None:
    """WRC10.2: tell the sound bank how heavy the man landing is (layers the next landing cue)."""
    try:
        if sfx is not None and hasattr(sfx, "impact_weight"):
            sfx.impact_weight = str(getattr(w, "weight_class", "heavy") or "heavy")
    except Exception:
        pass

class Interaction:
    """Single paired interaction between two wrestlers (grapple/throw, pullup, pin, or submission)."""

    def __init__(self, kind: str, paired_anims: dict, grapple_mode: str = "MASH", rng: random.Random | None = None) -> None:
        self.kind = kind  # "grapple", "pullup", "pin", "submission"
        self.paired_anims = paired_anims
        self.grapple_mode = grapple_mode
        self.rng: random.Random = rng if rng is not None else random.Random(42)
        self.done = False

        # Participants: for grapple (p1=initiator/left, p2=other); for pin/sub/pullup (actor, victim)
        self.p1 = None
        self.p2 = None
        self.actor = None
        self.victim = None
        self.winner = None
        self.loser = None

        self.phase = ""
        self.meter = 0.0
        self.timer = 0.0
        self.choose_guard = 0.0
        self.move_name = ""
        self.is_running_counter: bool = False
        self.fired_multi_impacts: set[int] = set()
        self.anchor_x = 0.0
        self.anchor_y = 0.0
        self.start_p1 = (0.0, 0.0)
        self.start_p2 = (0.0, 0.0)
        self.throw_start_atk = (0.0, 0.0, 0.0)
        self.throw_start_vic = (0.0, 0.0, 0.0)
        self.lockup_sep = 84.0
        self.lockup_clashed = False
        self.used_approach_assist = False
        self.grapple_stance: str = "front"  # "front" (collar-and-elbow) or "rear" (waistlock)
        self.approach_clash_t = 0.055
        self.approach_dur = 0.105
        self.push_pos = 0.0
        self.push_vel = 0.0
        self.clinch_squeeze = 0.0
        self.needle_vis = 0.0
        self.softeners_used: int = 0
        self.softener_cd: float = 0.0
        self.softener_anim_t: float = 0.0
        self.softener_actor = None
        self.break_attempts_p1: int = 0
        self.break_attempts_p2: int = 0
        self.corner_slammed_in_clinch: bool = False
        self.guard_prev_p1: bool = False
        self.guard_prev_p2: bool = False
        self.mash_elapsed = 0.0
        self.p1_tap_str = 0.14
        self.p2_tap_str = 0.14
        self.p1_last_tap_t = -1.0
        self.p2_last_tap_t = -1.0
        # Phase 3: Non-order-biased tick-batched contest inputs & accessible TIMING sweet-spot cursor!
        self._pending_contest_inputs: list[tuple] = []
        self.timing_cursor = 0.0
        self.timing_dir = 1.0
        self.timing_speed = TIMING_CURSOR_SPEED
        self.timing_p1_lock: tuple[float, str, float, float] | None = None  # (err, btn, sx, sy)
        self.timing_p2_lock: tuple[float, str, float, float] | None = None
        self.timing_first_lock_t: float | None = None
        self.ai_timing_target_1: float = 0.50
        self.ai_timing_target_2: float = 0.50
        self.ref_arrival_delay = 0.0
        self.cage_wall_slammed = False
        self.ref_down_callout_shown = False
        self.ai_mash_timer_1 = 0.18
        self.ai_mash_timer_2 = 0.18

        # Pure Timed Kick-Out / Submission Escape state
        self.pin_count = 0
        self.pin_cursor = 0.0
        self.pin_cursor_dir = 1.0
        self.pin_cursor_speed = 1.25
        self.pin_zone_lo = 0.35
        self.pin_zone_hi = 0.65
        self.pin_gold_lo = 0.45
        self.pin_gold_hi = 0.55
        self.pin_lockout = 0.0
        self.sub_hits = 0
        self.sub_hits_needed = 2
        self.sub_misses = 0
        self.cpu_kick_attempted_pass = False
        self.spirit_triggered = False
        # Sprint 2: Heel Dirty Pin (Feet on Ropes / Pulling Tights)
        self.dirty_pin: bool = False
        self.dirty_pin_label: str = ""
        self.dirty_pin_checked: bool = False
        # Pack 05: Mid-Match Wear Submissions (Boston Crab / Camel Clutch / Abdominal Stretch)
        self.is_midmatch_sub: bool = False
        self.started_from_prone: bool = False
        self.rope_cheat_active: bool = False
        self.rope_cheat_boo_fired: bool = False
        self.sub_damage_accum: float = 0.0
        self.sub_grunt_timer: float = 0.0
        self.contact_anchor: str = ""
        self.current_pose: str = ""
        self.escape_triggered: bool = False
        self.sub_break_reason: str = ""
        # Pack 07: 3-Actor Tag Team Double-Team Partner Track (Double Clothesline / Hart Attack)
        self.partner = None
        self.partner_apron_origin: tuple[float, float, str] | None = None

        self.reversal_armed = False
        self.whip_reversed = False
        self.impact_fired = False
        self.secondary_impact_fired = False
        self.defender_released = False
        self.damage_applied = False
        self.move_tick = 0
        self.move_snapshot: MoveSelectionSnapshot | None = None
        self.fired_sfx_cues: set[int] = set()
        self.move_trail_tick = 0.0
        self.last_move_frame = None
        self.last_grip_world: tuple[float, float, float] | None = None

        # Victory output if this interaction won the match (pinfall / tapout)
        self.match_winner = None
        self.match_loser = None
        self.victory_banner = ""
        # Chained transition request (e.g. pullup -> grapple, Tombstone X -> cross-arm pin)
        self.chain_grapple: tuple | None = None
        self.chain_pin: tuple | None = None
        self.tombstone_pin_armed: bool = False

    def participants(self) -> tuple:
        out = []
        for w in (self.p1, self.p2, self.actor, self.victim, self.winner, self.loser, self.partner):
            if w is not None and w not in out:
                if self.defender_released and w is self.loser:
                    continue
                out.append(w)
        return tuple(out)

    def involves(self, w) -> bool:
        if self.defender_released and w is self.loser:
            return False
        return w in (self.p1, self.p2, self.actor, self.victim, self.winner, self.loser, self.partner)

    def is_human(self, w) -> bool:
        return w is not None and getattr(w, "control", "CPU") != "CPU"

    def _has_paired(self, atk, vic, move_key: str | None = None) -> bool:
        # Unified 72-angle collision & physics engine across ALL 24 Legends (zero special-case paired art overrides!)
        return False

    def setup_timed_escape(
        self,
        victim,
        is_sub: bool = False,
        *,
        limb_wear: float = 0.0,
        dirty_pin: bool = False,
        is_midmatch_sub: bool = False,
    ) -> None:
        zone_w, speed = compute_escape_window(
            victim.damage,
            victim.finisher_stun_timer > 0.0,
            limb_wear=limb_wear,
            dirty_pin=dirty_pin,
        )
        if is_midmatch_sub:
            zone_w = min(0.50, zone_w * 1.18)
            speed = max(0.88, speed * 0.92)
        if getattr(victim, "free_facing", False):
            import difficulty3d                      # 3D difficulty: wider / narrower kick-out window
            zone_w = max(0.04, min(0.60, zone_w * difficulty3d.zone_scale(self.actor, victim)))
        center = self.rng.uniform(0.30, 0.70)
        self.pin_zone_lo = max(0.06, center - zone_w * 0.5)
        self.pin_zone_hi = min(0.94, center + zone_w * 0.5)
        gold_w = zone_w * 0.30
        self.pin_gold_lo = center - gold_w * 0.5
        self.pin_gold_hi = center + gold_w * 0.5
        self.pin_cursor = 0.0 if center >= 0.5 else 1.0
        self.pin_cursor_dir = 1.0 if center >= 0.5 else -1.0
        self.pin_cursor_speed = speed
        self.pin_lockout = 0.0
        self.cpu_kick_attempted_pass = False
        self.spirit_triggered = False
        if is_sub:
            self.sub_hits = 0
            if is_midmatch_sub:
                self.sub_hits_needed = 3 if victim.damage >= 82.0 else (2 if victim.damage >= 45.0 else 1)
            else:
                self.sub_hits_needed = 3 if (victim.damage >= 70.0 or victim.finisher_stun_timer > 0.0 or limb_wear >= 65.0) else 2
            self.sub_misses = 0

    def interrupt(self, breaker, sfx, callouts: list[FloatingCallout], manager: "MatchManager") -> None:
        """3rd-Man Break-Up! Free wrestler blasts an attacker out of a Pin, Submission, Pull-Up, or Grapple!"""
        if self.done:
            return
        push_dir = 1.0 if (self.anchor_x >= breaker.x) else -1.0
        if self.kind in ("pin", "submission"):
            assert self.actor is not None and self.victim is not None
            self.actor.z = 0.0
            self.actor.vz = 0.0
            self.actor.start_state("hit")
            self.actor.vx = push_dir * 260.0
            self.actor.damage = min(100.0, self.actor.damage + self.actor.sim_dmg_scale * (2.5))
            was_elevated = self.victim.z > 12.0
            if was_elevated:
                self.victim.start_state("fall")
                self.victim.vx = -push_dir * 120.0
                self.victim.vz = 60.0
            else:
                self.victim.z = 0.0
                self.victim.vz = 0.0
                self.victim.start_state("down")
                self.victim.down_duration = max(0.85, self.victim.compute_down_duration() * 0.5)
            self.victim.finisher_stun_timer = 0.0
            tag = "SUBMISSION BROKEN!" if self.kind == "submission" else "PIN BROKEN UP!!"
            manager.flash_banner(f"{breaker.name} BREAKS UP THE COVER!", 0.95)
            callouts.append(FloatingCallout(tag, self.anchor_x, self.anchor_y - 118.0, (112, 232, 255)))
        else:
            for w in self.participants():
                was_air = w.z > 12.0
                if w is self.winner or w is self.actor or w is self.p1:
                    w.z = 0.0
                    w.vz = 0.0
                    w.start_state("hit")
                    w.vx = push_dir * 210.0
                elif was_air:
                    # Mid-throw interruption while victim is elevated: safe physical fall to mat, zero z-teleport!
                    w.start_state("fall")
                    w.vx = -push_dir * 115.0
                    w.vz = 40.0
                else:
                    w.z = 0.0
                    w.vz = 0.0
                    w.start_state("idle")
            callouts.append(FloatingCallout("BROKEN UP!", self.anchor_x, self.anchor_y - 112.0, (255, 224, 96)))
        self.last_move_frame = None
        sfx.play("kick", x=self.anchor_x)
        sfx.play("crowd_ooh")
        sfx.play_crowd_pop(0.65)
        self.done = True

    def _enter_choose(self, winner, loser) -> None:
        self.phase = "choose"
        self.winner = winner
        self.loser = loser
        self.timer = 1.15
        self.choose_guard = 0.14
        self.reversal_armed = False

    def _resolve_grapple_choice(
        self,
        btn: str,
        sx: float,
        sy: float,
        winner,
        loser,
        manager: "MatchManager",
    ) -> str:
        """Resolve A/B/X/Y using current stance ('front'/'rear') and manager's CLASSIC/SIGNATURE loadout mode."""
        use_sig = getattr(manager, "grapple_loadout_mode", "CLASSIC") == "SIGNATURE"
        return resolve_grapple_move(
            btn,
            sx,
            sy,
            wrestler_id=winner.roster_id if winner is not None else None,
            target_damage=loser.damage if loser is not None else 0.0,
            roster_entry=ROSTER_BY_ID.get(winner.roster_id) if winner is not None else None,
            stance=self.grapple_stance,
            use_signature_loadout=use_sig,
        )

    def start_throw(
        self,
        move_name: str,
        sfx,
        manager: "MatchManager",
        whip_dir: float = 0.0,
        callouts: list[FloatingCallout] | None = None,
        allow_reverse: bool = True,
        input_btn: str = "",
    ) -> None:
        assert self.winner is not None and self.loser is not None
        # RC2 Weight-Class Lift Check: fatigued cruiserweight straining to hoist a fresh super-heavyweight!
        if allow_reverse and check_heavy_lift_strain(
            getattr(self.winner, "weight_class", "heavy"),
            getattr(self.loser, "weight_class", "heavy"),
            move_name,
            float(getattr(self.winner, "stamina", 100.0)),
            float(getattr(self.loser, "damage", 0.0)),
        ):
            fdir = 1.0 if self.winner.facing == "R" else -1.0
            self.winner.start_state("hit")
            self.winner.hit_stun_dur = HIT_STUN_RECOIL
            self.winner.vx = -fdir * 195.0
            self.loser.start_state("idle")
            self.loser.add_momentum(8.0)
            sfx.play("impact_grunt_heavy", x=self.winner.x)
            sfx.play("crowd_ooh")
            manager.flash_banner(f"TOO HEAVY!! {self.loser.name} BLOCKS THE LIFT!", 0.95)
            if getattr(manager, "commentary", None) is not None:
                manager.commentary.trigger("too_heavy", a=self.winner.name, b=self.loser.name, priority=66)
            if callouts is not None:
                callouts.append(FloatingCallout("TOO HEAVY!!", self.winner.x, self.winner.y - 122.0, (255, 168, 86)))
            self.done = True
            return

        mdef_check = MOVE_DEFS.get(move_name, {})
        if allow_reverse and mdef_check.get("tier") == "heavy" and self.loser.damage < 25.0:
            rev_chance = 1.0 if self.reversal_armed else 0.42
            if self.rng.random() < rev_chance:
                fdir = 1.0 if self.winner.facing == "R" else -1.0
                self.winner.start_state("hit")
                self.winner.hit_stun_dur = HIT_STUN_RECOIL
                self.winner.vx = -fdir * 240.0
                self.loser.start_state("idle")
                self.loser.add_momentum(10.0)
                sfx.play("parry", x=self.loser.x)
                manager.flash_banner(f"{self.loser.name} REVERSES {move_name}!", 0.95)
                if manager.telemetry is not None:
                    manager.telemetry.grapple_reversals += 1
                if callouts is not None:
                    callouts.append(FloatingCallout("REVERSED!", self.loser.x, self.loser.y - 122.0, (112, 224, 255)))
                self.done = True
                return

        self.phase = "throw"
        self.move_name = move_name
        self.timer = 0.0
        self.move_tick = 0
        self.impact_fired = False
        self.secondary_impact_fired = False
        self.defender_released = False
        self.damage_applied = False
        self.whip_reversed = False
        self.cage_wall_slammed = False
        self.fired_sfx_cues.clear()
        self.move_trail_tick = 0.0
        self.last_grip_world = None
        self.winner.record_attack("grapple")
        if manager.telemetry is not None:
            manager.telemetry.record_move(move_name)
        if move_name == "IRISH WHIP" and abs(whip_dir) > 0.35:
            self.winner.facing = "R" if whip_dir > 0 else "L"
        self.anchor_x = (self.winner.x + self.loser.x) * 0.5
        self.anchor_y = (self.winner.y + self.loser.y) * 0.5
        # Freeze immutable move-selection snapshot once at command acceptance (mid-move damage never swaps moves!)
        def_dmg_snap = normalize_accumulated_damage(self.loser.damage)
        self.move_snapshot = MoveSelectionSnapshot(
            move_id=move_name,
            input_btn=input_btn,
            defender_damage=def_dmg_snap,
            damage_tier=classify_damage_tier_label(def_dmg_snap),
            attacker_id=self.winner.roster_id,
            defender_id=self.loser.roster_id,
            facing=self.winner.facing,
            anchor_x=self.anchor_x,
            anchor_y=self.anchor_y,
            accept_tick=int(getattr(sfx, "sim_tick", 0) or 0),
        )
        self.throw_start_atk = (self.winner.x, self.winner.y, self.winner.z)
        self.throw_start_vic = (self.loser.x, self.loser.y, self.loser.z)
        self.winner.start_state("throw_atk")
        self.loser.start_state("throw_vic")
        if not has_tick_move_spec(move_name) and move_name not in MOVE_SFX_CUES:
            sfx.play("whiff", x=self.anchor_x)
        manager.flash_banner(f"{move_name}!", 0.85)

    def _kickout(self, sfx, manager: "MatchManager", was_sub: bool = False, callouts: list[FloatingCallout] | None = None, perfect: bool = False, spirit: bool = False) -> None:
        assert self.actor is not None and self.victim is not None
        fdir = 1.0 if self.actor.facing == "R" else -1.0
        # Pack 05 Move 25: Classic Hip-Toss Counter escape out of Abdominal Stretch!
        if was_sub and self.is_midmatch_sub and self.move_name == "ABDOMINAL STRETCH":
            self.escape_triggered = True
            self.sub_break_reason = "hip_toss_counter"
            self.actor.x = self.anchor_x + fdir * 34.0
            self.actor.y = self.anchor_y
            self.victim.x = self.anchor_x - fdir * 12.0
            self.victim.y = self.anchor_y
            self.actor.damage = min(100.0, self.actor.damage + self.actor.sim_dmg_scale * (2.4))
            self.actor.start_state("fall")
            self.actor.vx = fdir * 260.0
            self.actor.vz = 220.0
            self.victim.start_state("idle")
            self.victim.pose_override = "hiptoss_hurl"
            self.victim.add_momentum(14.0 if perfect else 9.0)
            if callouts is not None:
                callouts.append(FloatingCallout("HIP-TOSS COUNTER!!", self.anchor_x, self.anchor_y - 118.0, (112, 244, 152)))
            manager.flash_banner("HIP-TOSS COUNTER!!", 0.95)
            sfx.play("slam", x=self.anchor_x)
            sfx.play_crowd_pop(0.65)
            self.done = True
            return
        # Sprint 3 Explosive 2.9 Shoulder-Pop Kick-Out: smooth spring knock-away instead of harsh instant teleport!
        self.actor.x = self.anchor_x - fdir * 32.0
        self.actor.y = self.anchor_y
        self.victim.x = self.anchor_x + fdir * 18.0
        self.victim.y = self.anchor_y
        self.actor.start_state("hit")
        self.actor.hit_stun_dur = HIT_STUN_RECOIL
        self.actor.z = 12.0
        self.actor.vz = 115.0
        self.actor.vx = -fdir * (345.0 if (perfect or spirit or self.pin_count >= 2) else 275.0)
        self.victim.start_state("getup")
        self.victim.z = 14.0
        self.victim.vz = 185.0 if (spirit or self.pin_count >= 2) else 148.0
        self.victim.vx = fdir * 52.0
        was_fin_pin = float(getattr(self.victim, "finisher_stun_timer", 0.0)) > 0.0
        if was_fin_pin and not was_sub:
            self.victim._fin_kickouts = int(getattr(self.victim, "_fin_kickouts", 0)) + 1
        self.victim.finisher_stun_timer = 0.0
        self.victim.add_momentum(22.0 if spirit else (18.0 if perfect else 11.0))
        if manager.telemetry is not None and not was_sub:
            manager.telemetry.pin_kickouts += 1
            repeat_fin_ko = (
                int(getattr(self.victim, "_fin_kickouts", 0)) >= 2
                or (was_fin_pin and int(getattr(manager.telemetry, "finishers_hit", 0)) >= 2)
            )
            nf_ev = "second_finisher_kickout" if repeat_fin_ko else "near_fall_29"
            if spirit:
                manager.telemetry.near_falls_29 += 1
                manager.telemetry.record_moment(f"2.9!! {self.victim.name} FIGHTING SPIRIT KICK-OUT!", 82)
                if getattr(manager, "commentary", None) is not None:
                    manager.commentary.trigger(nf_ev, a=self.actor.name, b=self.victim.name, priority=86)
                if getattr(manager, "atmosphere", None) is not None:
                    manager.atmosphere.add_heat(20.0)
            elif self.pin_count >= 2:
                manager.telemetry.near_falls_29 += 1
                manager.telemetry.record_moment(f"2.9 NEAR-FALL!! {self.victim.name} BARELY KICKS OUT!", 68)
                if getattr(manager, "commentary", None) is not None:
                    manager.commentary.trigger(nf_ev, a=self.actor.name, b=self.victim.name, priority=78)
                if getattr(manager, "atmosphere", None) is not None:
                    manager.atmosphere.add_heat(15.0)
        if callouts is not None:
            if spirit:
                callouts.append(FloatingCallout("2.9!! SHOULDER UP!!", self.anchor_x, self.anchor_y - 122.0, (255, 224, 72)))
            elif not was_sub and self.pin_count >= 2:
                callouts.append(FloatingCallout("2.9!! SHOULDER UP!!", self.anchor_x, self.anchor_y - 114.0, (255, 224, 72)))
            elif perfect:
                callouts.append(FloatingCallout("PERFECT ESCAPE!", self.anchor_x, self.anchor_y - 110.0, (112, 244, 152)))
        manager.flash_banner("FIGHTING SPIRIT KICK OUT!" if spirit else ("ESCAPED THE HOLD!" if was_sub else "KICK OUT!"), 0.95)
        sfx.play("parry" if (perfect or spirit) else "kickout", x=self.anchor_x)
        if spirit or (not was_sub and self.pin_count >= 2):
            sfx.play("crowd_ooh")
            sfx.play_crowd_pop(0.95)
        else:
            sfx.play_crowd_pop(0.55)
        self.done = True

    def attempt_timed_escape(self, sfx, manager: "MatchManager", was_sub: bool, callouts: list[FloatingCallout] | None = None) -> None:
        if self.pin_lockout > 0.0 or self.victim is None or self.done:
            return
        in_gold = self.pin_gold_lo <= self.pin_cursor <= self.pin_gold_hi
        in_green = self.pin_zone_lo <= self.pin_cursor <= self.pin_zone_hi
        if in_green:
            if not was_sub:
                self._kickout(sfx, manager, was_sub=False, callouts=callouts, perfect=in_gold)
            else:
                self.sub_hits += 1
                sfx.play("parry", x=self.anchor_x)
                if self.sub_hits >= self.sub_hits_needed:
                    self._kickout(sfx, manager, was_sub=True, callouts=callouts, perfect=in_gold)
                else:
                    zone_w = self.pin_zone_hi - self.pin_zone_lo
                    center = self.rng.uniform(0.26, 0.74)
                    self.pin_zone_lo = max(0.06, center - zone_w * 0.5)
                    self.pin_zone_hi = min(0.94, center + zone_w * 0.5)
                    gold_w = zone_w * 0.30
                    self.pin_gold_lo = center - gold_w * 0.5
                    self.pin_gold_hi = center + gold_w * 0.5
                    self.cpu_kick_attempted_pass = False
                    if callouts is not None:
                        callouts.append(FloatingCallout(f"BREAK {self.sub_hits}/{self.sub_hits_needed}!", self.anchor_x, self.anchor_y - 110.0, (112, 244, 152)))
        else:
            self.pin_lockout = 0.48
            sfx.play("miss", x=self.anchor_x)
            if was_sub:
                self.sub_misses += 1
            if callouts is not None:
                callouts.append(FloatingCallout("MISS!", self.anchor_x, self.anchor_y - 102.0, (255, 112, 92)))

    def _break_stalemate(self, sfx, manager: "MatchManager", callouts: list[FloatingCallout] | None = None) -> None:
        """Clean symmetric shove-off when a grapple contest ends in an exact tie (zero P1 bias!)."""
        assert self.p1 is not None and self.p2 is not None
        left_w, right_w = (self.p1, self.p2) if self.p1.x <= self.p2.x else (self.p2, self.p1)
        left_w.start_state("idle")
        right_w.start_state("idle")
        left_w.vx, right_w.vx = -140.0, 140.0
        left_w.vy = right_w.vy = 0.0
        sfx.play("parry", x=self.anchor_x)
        manager.flash_banner("TIE-UP STALEMATE!", 0.75)
        if manager.telemetry is not None:
            manager.telemetry.grapple_stalemates += 1
        if callouts is not None:
            callouts.append(FloatingCallout("STALEMATE!", self.anchor_x, self.anchor_y - 118.0, (218, 228, 240)))
        self.done = True

    def _resolve_timing_contest(self, sfx, manager: "MatchManager", callouts: list[FloatingCallout] | None = None) -> None:
        """Resolve accessible TIMING grapple contest strictly by sweet-spot accuracy (never processing order!)."""
        assert self.p1 is not None and self.p2 is not None
        l1 = self.timing_p1_lock
        l2 = self.timing_p2_lock
        if l1 is None and l2 is None:
            self._break_stalemate(sfx, manager, callouts=callouts)
            return
        if l1 is not None and l2 is None:
            win_w, lose_w, (_, btn, sx, sy) = self.p1, self.p2, l1
        elif l2 is not None and l1 is None:
            win_w, lose_w, (_, btn, sx, sy) = self.p2, self.p1, l2
        else:
            # Both locked in: strictly compare distance to sweet spot (0.50), with small HP advantage scale
            eff1 = l1[0] * (1.0 + 0.18 * (self.p1.damage / 100.0))
            eff2 = l2[0] * (1.0 + 0.18 * (self.p2.damage / 100.0))
            if abs(eff1 - eff2) <= TIMING_TIE_TOLERANCE:
                self._break_stalemate(sfx, manager, callouts=callouts)
                return
            if eff1 < eff2:
                win_w, lose_w, (_, btn, sx, sy) = self.p1, self.p2, l1
            else:
                win_w, lose_w, (_, btn, sx, sy) = self.p2, self.p1, l2

        self.winner = win_w
        self.loser = lose_w
        if btn == "FIN" and win_w.momentum >= 100.0:
            win_w.momentum = 0.0
            f_zone = finisher_limb_zone(win_w.finisher_name)
            lw_val = lose_w.limb_wear_for(f_zone) if hasattr(lose_w, "limb_wear_for") else 0.0
            lose_w.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_val)
            sfx.play("finisher")
            if getattr(win_w, "alignment", "face") == "heel":
                sfx.play("crowd_boo")
            else:
                sfx.play_crowd_pop(0.95)
            if win_w.finisher_type == "submission" and manager.rules.win_sub and manager.match_mode not in ("LADDER", "ROYAL RUMBLE"):
                self._transition_to_submission_finisher(win_w, lose_w, sfx, manager)
            else:
                self.start_throw(win_w.finisher_name if win_w.finisher_type != "submission" else "PILEDRIVER", sfx, manager, whip_dir=sx, callouts=callouts)
        else:
            mv_sel = self._resolve_grapple_choice(btn, sx, sy, win_w, lose_w, manager)
            self.start_throw(mv_sel, sfx, manager, whip_dir=sx, callouts=callouts, input_btn=btn)

    def _transition_to_submission_finisher(self, attacker, victim, sfx, manager: "MatchManager") -> None:
        """Convert a grapple finisher victory cleanly into the attacker's signature submission hold."""
        self.kind = "submission"
        self.phase = ""
        self.actor = attacker
        self.victim = victim
        self.move_name = attacker.finisher_name
        self.timer = 0.0
        f_zone = finisher_limb_zone(attacker.finisher_name)
        lw_val = victim.limb_wear_for(f_zone) if hasattr(victim, "limb_wear_for") else 0.0
        self.setup_timed_escape(victim, is_sub=True, limb_wear=lw_val)
        self.anchor_x = victim.x
        self.anchor_y = victim.y
        attacker.facing = "R" if victim.x >= attacker.x else "L"
        attacker.start_state("sub_atk")
        victim.start_state("sub_vic")
        attacker.x = victim.x - (32.0 if attacker.facing == "R" else -32.0)
        attacker.y = victim.y + 4.0
        manager._record_submission_finisher_hooks(attacker, victim, sfx)

    def _apply_contest_batch(self, batch: list[tuple], sfx, manager: "MatchManager", callouts: list[FloatingCallout] | None = None) -> None:
        """Process all contest button presses arriving on the same tick symmetrically (zero P1 first-event bias!)."""
        if self.done or self.kind != "grapple" or self.phase != "mash" or not batch:
            return
        assert self.p1 is not None and self.p2 is not None

        if self.grapple_mode == "TIMING":
            for who, btn, sx, sy in batch:
                err = abs(self.timing_cursor - 0.50)
                if who is self.p1 and self.timing_p1_lock is None:
                    self.timing_p1_lock = (err, btn, sx, sy)
                    if self.timing_first_lock_t is None:
                        self.timing_first_lock_t = self.mash_elapsed
                    sfx.play("mash", x=self.anchor_x, variant=3 if err <= 0.12 else 1)
                elif who is self.p2 and self.timing_p2_lock is None:
                    self.timing_p2_lock = (err, btn, sx, sy)
                    if self.timing_first_lock_t is None:
                        self.timing_first_lock_t = self.mash_elapsed
                    sfx.play("mash", x=self.anchor_x, variant=3 if err <= 0.12 else 1)
            # If both players have locked in on the same tick (or answered), resolve immediately!
            if self.timing_p1_lock is not None and self.timing_p2_lock is not None:
                self._resolve_timing_contest(sfx, manager, callouts=callouts)
            return

        # MASH MODE (Classic Live-Threshold): apply BOTH participants' impulses into net meter BEFORE threshold check!
        valid_taps: list[tuple] = []
        for who, btn, sx, sy in batch:
            last_attr = "p1_last_tap_t" if who is self.p1 else "p2_last_tap_t"
            last_t = getattr(self, last_attr)
            if last_t >= 0.0 and (self.mash_elapsed - last_t) < MASH_MIN_TAP_INTERVAL:
                continue
            setattr(self, last_attr, self.mash_elapsed)
            energy_ratio = max(0.22, (100.0 - who.damage) / 100.0)
            stam_mult = stamina_fatigue_mult(who.stamina)
            sign = 1.0 if who is self.p1 else -1.0
            tap_attr = "p1_tap_str" if who is self.p1 else "p2_tap_str"
            cur_tap = getattr(self, tap_attr)
            floor_tap = 0.065 + 0.042 * energy_ratio
            step = cur_tap * stam_mult * sign
            setattr(self, tap_attr, max(floor_tap, cur_tap - 0.006))
            prev_lead = self.meter if who is self.p1 else -self.meter
            old_tier = 3 if prev_lead >= 0.84 else (2 if prev_lead >= 0.66 else (1 if prev_lead >= 0.46 else 0))
            self.meter = max(-1.0, min(1.0, self.meter + step))
            push_dir = sign if (self.p1.facing == "R") else -sign
            self.push_vel += push_dir * 145.0
            self.clinch_squeeze = min(12.0, self.clinch_squeeze + 7.5)
            valid_taps.append((who, btn, sx, sy, old_tier))

        if not valid_taps:
            return

        for who, btn, sx, sy, old_tier in valid_taps:
            lead = self.meter if who is self.p1 else -self.meter
            new_tier = 3 if lead >= 0.84 else (2 if lead >= 0.66 else (1 if lead >= 0.46 else 0))
            sfx.play("mash", x=self.anchor_x, variant=new_tier)
            if new_tier > old_tier and self.is_human(who):
                sfx.play("tier_up", x=self.anchor_x)

        # Classic Live Threshold execution after real tug-of-war struggle window (>= 0.42s)!
        if self.mash_elapsed >= 0.42:
            scored = []
            for who, btn, sx, sy, _ in valid_taps:
                other = self.p2 if who is self.p1 else self.p1
                lead = self.meter if who is self.p1 else -self.meter
                if btn == "FIN" and who.momentum >= 100.0 and lead >= 0.35:
                    scored.append((lead + 1.0, 0, who, other, "FIN", sx, sy, "FIN"))
                    continue
                chosen_mv = self._resolve_grapple_choice(btn, sx, sy, who, other, manager)
                m_tier = MOVE_DEFS.get(chosen_mv, {}).get("tier", "med")
                if chosen_mv in ("IRISH WHIP", "BACK DROP", "HIP TOSS", "HEADBUTT", "EYE RAKE"):
                    req_lead = 0.46
                elif has_tick_move_spec(chosen_mv):
                    req_lead = 0.62
                elif m_tier == "heavy":
                    req_lead = 0.84
                else:
                    req_lead = 0.62
                if self.grapple_stance == "rear" and chosen_mv in ("BACK DROP", "SUPLEX", "VERTICAL SUPLEX", "ATOMIC DROP"):
                    req_lead -= 0.12
                if other.damage >= 70.0:
                    req_lead -= 0.14
                if lead >= req_lead:
                    btn_rank = BUTTON_PRIORITY.index(btn) if btn in BUTTON_PRIORITY else 9
                    scored.append((lead, -btn_rank, who, other, chosen_mv, sx, sy, btn))
            if scored:
                scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
                _, _, win_w, lose_w, mv_tag, sx, sy, win_btn = scored[0]
                if mv_tag == "FIN":
                    win_w.momentum = 0.0
                    f_zone = finisher_limb_zone(win_w.finisher_name)
                    lw_val = lose_w.limb_wear_for(f_zone) if hasattr(lose_w, "limb_wear_for") else 0.0
                    lose_w.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_val)
                    sfx.play("finisher")
                    if getattr(win_w, "alignment", "face") == "heel":
                        sfx.play("crowd_boo")
                    else:
                        sfx.play_crowd_pop(0.95)
                    self.winner, self.loser = win_w, lose_w
                    if win_w.finisher_type == "submission" and manager.rules.win_sub and manager.match_mode not in ("LADDER", "ROYAL RUMBLE"):
                        self._transition_to_submission_finisher(win_w, lose_w, sfx, manager)
                    else:
                        move_exec = win_w.finisher_name if win_w.finisher_type != "submission" else "PILEDRIVER"
                        self.start_throw(move_exec, sfx, manager, whip_dir=sx, callouts=callouts, input_btn="FIN")
                else:
                    self.winner, self.loser = win_w, lose_w
                    self.start_throw(mv_tag, sfx, manager, whip_dir=sx, callouts=callouts, input_btn=win_btn)
                return

        if self.meter >= 1.0:
            self._enter_choose(self.p1, self.p2)
        elif self.meter <= -1.0:
            self._enter_choose(self.p2, self.p1)

    def flush_pending_contest_inputs(self, sfx, manager: "MatchManager", callouts: list[FloatingCallout] | None = None) -> None:
        if not self._pending_contest_inputs:
            return
        batch = list(self._pending_contest_inputs)
        self._pending_contest_inputs.clear()
        self._apply_contest_batch(batch, sfx, manager, callouts=callouts)

    def _do_clinch_softener(self, actor, other, sfx, manager: "MatchManager", sparks, waves, dusts, callouts, fx_factory, crowd_fx=None) -> bool:
        """Quick in-clinch Knee Lift / Forearm Club softener (up to 2 per grapple, shifts needle without ending tie-up!)."""
        if self.softeners_used >= 2 or self.softener_cd > 0.0 or self.phase != "mash":
            return False
        self.softeners_used += 1
        self.softener_cd = 0.28
        self.softener_anim_t = 0.20
        self.softener_actor = actor
        dmg = 2.4 * actor.power_mult * getattr(other, "damage_taken_mult", 1.0)
        other.damage = min(100.0, other.damage + other.sim_dmg_scale * (dmg))
        other.since_hit_timer = 0.0
        other.hit_flash = 0.10
        other.stamina = max(0.0, other.stamina - 8.0)
        actor.add_momentum(2.5)
        sign = 1.0 if actor is self.p1 else -1.0
        self.meter = max(-1.0, min(1.0, self.meter + 0.18 * sign))
        push_dir = sign if (self.p1.facing == "R") else -sign
        self.push_vel += push_dir * 165.0
        self.clinch_squeeze = 11.0
        sfx.play("kick", x=self.anchor_x, volume=0.82)
        sfx.play("impact_grunt", x=other.x)
        if fx_factory is not None:
            fx_factory(sparks, waves, dusts, (actor.x + other.x) * 0.5, self.anchor_y - 32.0, heavy=False)
        if callouts is not None:
            callouts.append(FloatingCallout("CLINCH KNEE!", self.anchor_x, self.anchor_y - 118.0, (255, 224, 92)))
        if crowd_fx is not None and hasattr(crowd_fx, "trigger_commentator"):
            crowd_fx.trigger_commentator("point", 0.90)
        return True

    def _attempt_shove_off(self, actor, other, sfx, manager: "MatchManager", callouts=None) -> bool:
        """Active WWF Royal Rumble-style grapple break-out / shove-off (Guard/LT while even or losing!)."""
        if self.phase != "mash" or self.done:
            return False
        if actor is self.p1:
            self.break_attempts_p1 += 1
            attempts = self.break_attempts_p1
        else:
            self.break_attempts_p2 += 1
            attempts = self.break_attempts_p2
        actor.stamina = max(0.0, actor.stamina - 6.0)
        can_break = (
            abs(self.meter) < 0.36
            or attempts >= 2
            or (actor.stamina > other.stamina + 16.0)
            or self.rng.random() < 0.28
        )
        if can_break:
            left_w, right_w = (self.p1, self.p2) if self.p1.x <= self.p2.x else (self.p2, self.p1)
            left_w.start_state("idle")
            right_w.start_state("idle")
            left_w.vx, right_w.vx = -195.0, 195.0
            left_w.vy = right_w.vy = 0.0
            sfx.play("parry", x=self.anchor_x)
            manager.flash_banner(f"{actor.name} SHOVES FREE!", 0.75)
            if callouts is not None:
                callouts.append(FloatingCallout("SHOVE OFF!", self.anchor_x, self.anchor_y - 118.0, (132, 224, 255)))
            self.done = True
            return True
        # Resisted attempt still claws back leverage toward neutral!
        sign = 1.0 if actor is self.p1 else -1.0
        self.meter = max(-1.0, min(1.0, self.meter + 0.09 * sign))
        sfx.play("guard_block", x=self.anchor_x)
        if callouts is not None:
            callouts.append(FloatingCallout("PUSHING FREE!", actor.x, actor.y - 112.0, (214, 226, 240)))
        return False

    def _attempt_skill_reversal(self, sfx, manager: "MatchManager", callouts=None, crowd_fx=None) -> bool:
        """Active defender skill reversal during the opening window of a non-finisher throw."""
        if self.phase != "throw" or self.done or self.impact_fired:
            return False
        if self.winner is None or self.loser is None:
            return False
        rev_win = trait_skill_reversal_window(getattr(self.loser, "trait", ""))
        if self.timer >= rev_win:
            return False
        mdef = MOVE_DEFS.get(self.move_name, {})
        if mdef.get("tier") == "finisher" or self.move_name == "IRISH WHIP":
            return False
        if self.loser.damage >= 48.0 or self.loser.stamina < 22.0:
            return False
        is_tech = getattr(self.loser, "trait", "") == "technical_master"
        self.loser.stamina = max(0.0, self.loser.stamina - 18.0)
        fdir = 1.0 if self.winner.facing == "R" else -1.0
        self.winner.z = 0.0
        self.loser.z = 0.0
        self.winner.start_state("hit")
        self.winner.hit_stun_dur = HIT_STUN_RECOIL
        self.winner.vx = -fdir * 235.0
        self.loser.start_state("idle")
        self.loser.vx = fdir * 95.0
        self.loser.add_momentum(18.0 if is_tech else 12.0)
        sfx.play("parry", x=self.loser.x)
        sfx.play("crowd_ooh")
        manager.flash_banner(f"{self.loser.name} REVERSES {self.move_name}!!", 0.95)
        if manager.telemetry is not None:
            manager.telemetry.grapple_reversals += 1
        if getattr(manager, "commentary", None) is not None:
            manager.commentary.trigger("reversal", a=self.loser.name, b=self.winner.name, move=self.move_name, priority=68, crowd_fx=crowd_fx)
        if getattr(manager, "atmosphere", None) is not None:
            manager.atmosphere.add_heat(10.0)
        if callouts is not None:
            tag_s = "TECHNICAL COUNTER!!" if is_tech else "SKILL REVERSAL!!"
            callouts.append(FloatingCallout(tag_s, self.loser.x, self.loser.y - 124.0, (112, 244, 196)))
        if crowd_fx is not None and hasattr(crowd_fx, "trigger_commentator"):
            crowd_fx.trigger_commentator("shock", 1.25)
        self.done = True
        return True

    def on_button(self, who, btn: str, stick_x: float, stick_y: float, sfx, manager: "MatchManager", callouts: list[FloatingCallout] | None = None, defer_contest: bool = False) -> None:
        if self.done:
            return
        if self.kind == "pin":
            if who is self.victim and btn in ("A", "B", "X", "Y"):
                self.attempt_timed_escape(sfx, manager, was_sub=False, callouts=callouts)
            return
        if self.kind == "submission":
            if who is self.victim and btn in ("A", "B", "X", "Y"):
                self.attempt_timed_escape(sfx, manager, was_sub=True, callouts=callouts)
            return
        if self.kind != "grapple":
            return

        if self.phase == "throw" and self.move_name == "IRISH WHIP" and not self.whip_reversed:
            if who is self.loser and btn == "Y" and self.timer < 0.18:
                assert self.winner is not None and self.loser is not None
                self.whip_reversed = True
                self.winner, self.loser = self.loser, self.winner
                self.winner.facing = "L" if self.winner.facing == "R" else "R"
                self.timer = 0.0
                self.winner.add_momentum(8.0)
                sfx.play("parry", x=self.anchor_x)
                manager.flash_banner("IRISH WHIP REVERSED!", 0.85)
                if manager.telemetry is not None:
                    manager.telemetry.grapple_reversals += 1
                if callouts is not None:
                    callouts.append(FloatingCallout("REVERSED!", self.anchor_x, self.anchor_y - 115.0, (112, 224, 255)))
            return
        if self.phase == "throw" and who is self.winner and btn == "X":
            if can_chain_tombstone_pin(self.move_name, self.move_tick, True):
                self.tombstone_pin_armed = True
            return

        if self.phase == "tie":
            sim_grapple.press(self, who, btn, stick_x, stick_y)
            return

        if self.phase == "mash":
            if btn == "TAUNT":
                other = self.p2 if who is self.p1 else self.p1
                lead = self.meter if who is self.p1 else -self.meter
                if lead > 0.10:
                    self._do_clinch_softener(who, other, sfx, manager, [], [], [], callouts, None)
                else:
                    self._attempt_shove_off(who, other, sfx, manager, callouts=callouts)
                return
            if defer_contest:
                self._pending_contest_inputs.append((who, btn, stick_x, stick_y))
            else:
                self._apply_contest_batch([(who, btn, stick_x, stick_y)], sfx, manager, callouts=callouts)
            return

        if self.phase == "choose":
            if who is self.loser and btn == "X" and self.loser is not None and self.loser.damage < 35.0:
                self.reversal_armed = True
            elif who is self.winner and self.choose_guard <= 0.0:
                mv_sel = self._resolve_grapple_choice(btn, stick_x, stick_y, self.winner, self.loser, manager)
                self.start_throw(mv_sel, sfx, manager, whip_dir=stick_x, callouts=callouts, input_btn=btn)

    def _apply_move_state(self, atk, vic, mf, ring=None, blend: float = 1.0, defender_owned: bool = True) -> str:
        self.last_move_frame = mf
        fdir = 1.0 if atk.facing == "R" else -1.0
        old_ax = atk.x
        old_vx = vic.x if defender_owned else 0.0
        hit_wall = ""
        if ring is not None:
            vic_span = fdir * mf.vic_dx if defender_owned else fdir * mf.atk_dx
            vic_rx = getattr(vic, "body_rx", 30.0) if defender_owned else getattr(atk, "body_rx", 30.0)
            ax, ay, hit_wall = clamp_interaction_anchor(
                self.anchor_x,
                self.anchor_y,
                fdir * mf.atk_dx,
                vic_span,
                getattr(atk, "body_rx", 30.0),
                vic_rx,
                ring,
                atk.outside_ring,
            )
            self.anchor_x, self.anchor_y = ax, ay
        tx_a = self.anchor_x + fdir * mf.atk_dx
        ty_a = self.anchor_y + mf.atk_dy + (2.0 if mf.atk_in_front else -2.0)
        tz_a = mf.atk_z
        tx_v = self.anchor_x + fdir * mf.vic_dx
        ty_v = self.anchor_y + mf.vic_dy + (-2.0 if mf.atk_in_front else 2.0)
        tz_v = mf.vic_z

        if blend < 1.0:
            b = max(0.0, min(1.0, blend))
            b = b * b * (3.0 - 2.0 * b)
            sa_x, sa_y, sa_z = self.throw_start_atk
            tx_a = sa_x + (tx_a - sa_x) * b
            ty_a = sa_y + (ty_a - sa_y) * b
            tz_a = sa_z + (tz_a - sa_z) * b
            if defender_owned:
                sv_x, sv_y, sv_z = self.throw_start_vic
                tx_v = sv_x + (tx_v - sv_x) * b
                ty_v = sv_y + (ty_v - sv_y) * b
                tz_v = sv_z + (tz_v - sv_z) * b

        atk.pose_override = mf.atk_pose
        atk.pose_angle = mf.atk_angle
        atk.x, atk.y, atk.z = tx_a, ty_a, tz_a
        if mf.atk_pose == "run":
            atk.anim_dist += abs(atk.x - old_ax)

        if defender_owned:
            vic.pose_override = mf.vic_pose
            vic.pose_angle = mf.vic_angle
            vic.x, vic.y, vic.z = tx_v, ty_v, tz_v
            vic.facing = atk.facing if mf.vic_same_facing else ("L" if atk.facing == "R" else "R")
            if mf.vic_pose == "run":
                vic.anim_dist += abs(vic.x - old_vx)
        return hit_wall

    def _fire_move_sfx(self, p: float, sfx) -> None:
        for idx, (cue_p, cue_sfx) in enumerate(MOVE_SFX_CUES.get(self.move_name, ())):
            if p >= cue_p and idx not in self.fired_sfx_cues:
                self.fired_sfx_cues.add(idx)
                sfx.play(cue_sfx, x=self.anchor_x)

    def _emit_vic_trail(self, dt: float, atk, vic, mf, trails: list[MotionTrail] | None) -> None:
        if not mf.vic_trail or trails is None:
            return
        self.move_trail_tick += dt
        if self.move_trail_tick >= 0.028:
            self.move_trail_tick = 0.0
            fr, fx = vic.current_frame()
            ang_n = vic.pose_angle % 360
            half_h = int(round(getattr(vic, "half_h32", 46.0)))
            if ang_n == 0:
                tx = int(vic.x * 0.5) - fx
                ty = int(vic.y * 0.5) - fr.get_height() + 4 - int(vic.z * 0.5)
            else:
                tx = int(vic.x * 0.5) - fr.get_width() // 2
                ty = int(vic.y * 0.5) - fr.get_height() // 2 - half_h + 4 - int(vic.z * 0.5)
            trails.append(MotionTrail(fr, tx, ty, atk.color, alpha=110))

    def active_paired_frame(self) -> tuple[pygame.Surface | None, float, float]:
        if self.done:
            return None, 0.0, 0.0
        if self.kind == "pullup" and self._has_paired(self.actor, self.victim, "HAIR PULL"):
            surf, _ = self.paired_anims[(self.actor.roster_id, self.victim.roster_id)]["HAIR PULL"][self.actor.facing][0]
            return surf, self.anchor_x, self.anchor_y
        if self.kind == "pin" and self._has_paired(self.actor, self.victim, "PIN"):
            surf, _ = self.paired_anims[(self.actor.roster_id, self.victim.roster_id)]["PIN"][self.actor.facing][0]
            return surf, self.anchor_x, self.anchor_y
        if self.kind == "grapple" and self.p1 is not None and self.p2 is not None:
            if self.phase in ("approach", "mash", "choose") and self._has_paired(self.p1, self.p2, "LOCKUP"):
                leader = self.p1 if self.meter >= 0.0 else self.p2
                other = self.p2 if leader is self.p1 else self.p1
                frames = self.paired_anims[(leader.roster_id, other.roster_id)]["LOCKUP"][leader.facing]
                idx = 1 if (self.phase == "choose" or abs(self.meter) > 0.55) else 0
                surf, _ = frames[idx]
                jitter = (2.0 if int(self.timer * 18.0) % 2 == 0 else -2.0) if self.phase == "mash" else 0.0
                push = self.meter * 18.0 * (1.0 if self.p1.facing == "R" else -1.0)
                return surf, self.anchor_x + push + jitter, self.anchor_y
            if self.phase == "throw" and self._has_paired(self.winner, self.loser, self.move_name):
                mdef = MOVE_DEFS[self.move_name]
                frames = self.paired_anims[(self.winner.roster_id, self.loser.roster_id)][self.move_name][self.winner.facing]
                p = min(0.999, self.timer / mdef["dur"])
                fdir = 1.0 if self.winner.facing == "R" else -1.0
                if len(frames) == 5:
                    idx = 0 if p < 0.16 else 1 if p < 0.34 else 2 if p < 0.62 else 3 if p < 0.80 else 4
                else:
                    idx = min(len(frames) - 1, int(p * len(frames)))
                shift = 0.0
                if self.move_name == "BODY SLAM" and p > 0.62:
                    shift = fdir * 26.0 * ((p - 0.62) / 0.38)
                elif self.move_name in ("SUPLEX", "BACK DROP") and p > 0.55:
                    shift = -fdir * 32.0 * ((p - 0.55) / 0.45)
                surf, _ = frames[idx]
                return surf, self.anchor_x + shift, self.anchor_y
        return None, 0.0, 0.0

    def ref_xy(self) -> tuple[float, float]:
        """WRC8.2: where the referee goes, in world coordinates: the pinned or held man. The anchor
        is in the pair frame (pair_frame.py) while a 3D interaction updates, and up to 215 px from
        the bodies in world terms, so the ref walked to empty canvas and counted from there."""
        xy = getattr(self, "_ref_world_xy", None)
        if xy is not None:
            return xy
        v = self.victim
        return (float(v.x), float(v.y)) if v is not None else (float(self.anchor_x), float(self.anchor_y))

    def update(self, dt: float, ring, ref, sfx, sparks, waves, dusts, callouts, trails, manager: "MatchManager", fx_factory, wrestlers: list | None = None, crowd_fx=None, controls_map: dict | None = None) -> tuple[float, float]:
        if self.done:
            return 0.0, 0.0

        if self.kind == "pullup":
            assert self.actor is not None and self.victim is not None
            self.timer += dt
            p = min(1.0, self.timer / 0.42)
            self._apply_move_state(
                self.actor,
                self.victim,
                evaluate_move_frame("HAIR PULL", p, atk_h_scale=self.actor.standing_h, vic_h_scale=self.victim.standing_h),
                ring=ring,
            )
            if self.timer >= 0.44:
                self.chain_grapple = (self.actor, self.victim, 0.05)
                self.done = True
            return 0.0, 0.0

        if self.kind == "submission":
            assert self.actor is not None and self.victim is not None
            self.timer += dt
            self.victim.since_hit_timer = 0.0
            sub_mv = self.move_name or "SHARPSHOOTER"
            sub_zone = limb_zone_for_move(sub_mv, getattr(self.actor, "ai_style", "")) if self.is_midmatch_sub else finisher_limb_zone(sub_mv)
            lw_sub = self.victim.limb_wear_for(sub_zone) if hasattr(self.victim, "limb_wear_for") else 0.0
            drain_mult, _ = limb_submission_pressure(lw_sub)
            allow_tapout_now = True
            if self.is_midmatch_sub:
                p5_res = evaluate_pack05_submission_tick(self, self.actor, self.victim, ring, ref)
                if p5_res.get("action") == "ref_rope_cheat_break":
                    self.sub_break_reason = "ref_rope_cheat_break"
                    sfx.play("ref_whistle", x=ref.x if ref is not None else self.anchor_x)
                    sfx.play("crowd_boo")
                    if ref is not None:
                        if hasattr(ref, "trigger_rope_break"):
                            ref.trigger_rope_break()
                        if hasattr(ref, "dq_warnings"):
                            w_cnt = ref.dq_warnings.get(id(self.actor), 0) + 1
                            ref.dq_warnings[id(self.actor)] = w_cnt
                    self.actor.start_state("hit")
                    self.actor.hit_stun_dur = HIT_STUN_RECOIL
                    self.victim.start_state("idle")
                    manager.flash_banner("CAUGHT HOLDING THE ROPES!! CLEAN BREAK!", 1.15)
                    callouts.append(FloatingCallout("REF CATCHES ROPE GRAB!!", self.anchor_x, self.anchor_y - 118.0, (255, 196, 72)))
                    self.done = True
                    return 0.0, 0.0
                p5_mult = float(p5_res.get("pressure_mult", 1.0))
                allow_tapout_now = bool(p5_res.get("allow_tapout", False)) and bool(manager.rules.win_sub)
                if self.rope_cheat_active and not self.rope_cheat_boo_fired:
                    self.rope_cheat_boo_fired = True
                    sfx.play("crowd_boo")
                    callouts.append(FloatingCallout("HOLDING THE ROPES!!", self.actor.x, self.actor.y - 118.0, (255, 118, 86)))
                dps, dmg_cap = (
                    (0.95, 4.8) if sub_mv == "CAMEL CLUTCH" else (
                        (0.85, 4.5) if sub_mv == "ABDOMINAL STRETCH" else (0.85, 4.2)
                    )
                )
                d_step = min(max(0.0, dmg_cap - self.sub_damage_accum), dps * p5_mult * drain_mult * dt)
                self.sub_damage_accum += d_step
                self.victim.damage = min(100.0, self.victim.damage + self.victim.sim_dmg_scale * (d_step))
                if hasattr(self.victim, "apply_limb_wear"):
                    if sub_mv == "BOSTON CRAB":
                        self.victim.apply_limb_wear("legs", 4.2 * p5_mult * dt)
                        self.victim.apply_limb_wear("torso", 1.4 * dt)
                    elif sub_mv == "CAMEL CLUTCH":
                        self.victim.apply_limb_wear("torso", 3.6 * p5_mult * dt)
                        self.victim.apply_limb_wear("head", 2.8 * p5_mult * dt)
                    elif sub_mv == "ABDOMINAL STRETCH":
                        self.victim.apply_limb_wear("torso", 3.8 * p5_mult * dt)
                self.sub_grunt_timer += dt
                if self.timer >= 0.45 and self.sub_grunt_timer >= 0.55:
                    self.sub_grunt_timer = 0.0
                    sfx.play("impact_grunt", x=self.victim.x)
            else:
                self.victim.damage = min(100.0, self.victim.damage + self.victim.sim_dmg_scale * (2.4 * drain_mult * dt))
                if hasattr(self.victim, "apply_limb_wear"):
                    self.victim.apply_limb_wear(sub_zone, 5.0 * dt)
            if self.pin_lockout > 0.0:
                self.pin_lockout = max(0.0, self.pin_lockout - dt)
            self.pin_cursor += self.pin_cursor_dir * self.pin_cursor_speed * dt
            if self.pin_cursor >= 1.0:
                self.pin_cursor = 1.0
                self.pin_cursor_dir = -1.0
                self.cpu_kick_attempted_pass = False
            elif self.pin_cursor <= 0.0:
                self.pin_cursor = 0.0
                self.pin_cursor_dir = 1.0
                self.cpu_kick_attempted_pass = False

            near_rope_vic = (not self.victim.outside_ring) and ring.is_near_ropes(self.victim.x, self.victim.y)
            self._apply_move_state(
                self.actor,
                self.victim,
                evaluate_submission_frame(
                    sub_mv,
                    self.timer,
                    atk_h_scale=self.actor.standing_h,
                    vic_h_scale=self.victim.standing_h,
                    rope_cheat=self.rope_cheat_active,
                    near_rope=near_rope_vic,
                ),
                ring=ring,
            )

            # Rope break check (skip auto rope break while heel is actively cheating on Abdominal Stretch!)
            if near_rope_vic and self.timer >= 0.85 and not (self.is_midmatch_sub and sub_mv == "ABDOMINAL STRETCH" and self.rope_cheat_active):
                self._kickout(sfx, manager, was_sub=True, callouts=callouts)
                if manager.telemetry is not None:
                    manager.telemetry.rope_breaks += 1
                if getattr(manager, "commentary", None) is not None:
                    manager.commentary.trigger("rope_break", a=self.actor.name, b=self.victim.name, priority=64, crowd_fx=crowd_fx)
                manager.flash_banner("ROPE BREAK!", 1.1)
                callouts.append(FloatingCallout("ROPE BREAK!", self.anchor_x, self.anchor_y - 110.0, (124, 214, 255)))
                return 0.0, 0.0

            if not self.is_human(self.victim) and self.pin_lockout <= 0.0 and self.timer >= 0.65:
                if not self.cpu_kick_attempted_pass and (self.pin_zone_lo - 0.07 <= self.pin_cursor <= self.pin_zone_hi + 0.07):
                    self.cpu_kick_attempted_pass = True
                    dmg_f = self.victim.damage / 100.0
                    acc = max(0.18, 0.90 - (dmg_f ** 1.35) * 0.64)
                    if lw_sub >= 55.0:
                        acc = max(0.12, acc * 0.82)
                    if self.rng.random() < acc:
                        self.pin_cursor = max(self.pin_zone_lo + 0.01, min(self.pin_zone_hi - 0.01, self.pin_cursor))
                    else:
                        self.pin_cursor = max(0.02, self.pin_zone_lo - 0.05) if self.pin_cursor < 0.5 else min(0.98, self.pin_zone_hi + 0.05)
                    self.attempt_timed_escape(sfx, manager, was_sub=True, callouts=callouts)
                    if self.done:
                        return 0.0, 0.0

            if self.is_midmatch_sub and not allow_tapout_now and self.timer >= 4.2:
                self._kickout(sfx, manager, was_sub=True, callouts=callouts)
                return 0.0, 0.0

            if self.grapple_mode == sim_grapple.SIM_MODE and self.victim.damage < sim_grapple.SIM_TAP_DAMAGE:
                allow_tapout_now = False          # 3D sim style: only a worn-down wrestler taps
            if self.is_midmatch_sub and not allow_tapout_now and self.timer >= 4.2:
                self._kickout(sfx, manager, was_sub=True, callouts=callouts)
                return 0.0, 0.0
            if allow_tapout_now and (self.timer >= 5.6 or (self.sub_misses >= 3 and self.timer >= 2.2)):
                sfx.play_bell_finish()
                if getattr(self.actor, "alignment", "face") == "heel":
                    sfx.play("crowd_boo")
                sfx.play_crowd_pop(0.75 if getattr(self.actor, "alignment", "face") == "heel" else 1.0)
                sfx.set_mode("victory")
                self.match_winner = self.actor
                self.match_loser = self.victim
                self.victory_banner = f"TAP OUT!  {self.actor.name} WINS!"
                self.actor.start_state("celebrate")
                self.victim.start_state("down")
                self.victim.down_duration = 999.0
                self.done = True
                return 0.18, 7.0
            return 0.0, 0.0

        if self.kind == "pin":
            assert self.actor is not None and self.victim is not None
            # Ref Bump & Ref Arrival Sync: pause pin progression while bumped, or briefly while ref sprints in!
            if getattr(ref, "is_bumped", False):
                if not self.ref_down_callout_shown:
                    self.ref_down_callout_shown = True
                    manager.flash_banner("NO REFEREE TO COUNT!!", 1.2)
                    callouts.append(FloatingCallout("REF IS DOWN!!", ref.x, ref.y - 108.0, (255, 118, 92)))
            elif self.pin_count == 0 and ref is not None and math.hypot(ref.x - self.ref_xy()[0], ref.y - self.ref_xy()[1]) > 115.0 and self.ref_arrival_delay < PIN_REF_MAX_DELAY:
                self.ref_arrival_delay += dt
            else:
                self.timer += dt
            if self.pin_lockout > 0.0:
                self.pin_lockout = max(0.0, self.pin_lockout - dt)
            self.pin_cursor += self.pin_cursor_dir * self.pin_cursor_speed * dt
            if self.pin_cursor >= 1.0:
                self.pin_cursor = 1.0
                self.pin_cursor_dir = -1.0
                self.cpu_kick_attempted_pass = False
            elif self.pin_cursor <= 0.0:
                self.pin_cursor = 0.0
                self.pin_cursor_dir = 1.0
                self.cpu_kick_attempted_pass = False

            if not self._has_paired(self.actor, self.victim, "PIN"):
                self.actor.pose_override = "pin_cover" if "pin_cover" in self.actor.anims else "getup"
                self.actor.draw_offset_y = -2.0
                self.victim.pose_override = "down"

            if (not self.victim.outside_ring) and ring.is_near_ropes(self.victim.x, self.victim.y) and self.timer >= PIN_ROPE_BREAK_TIME and not self.dirty_pin:
                if ref is not None and hasattr(ref, "trigger_rope_break"):
                    ref.trigger_rope_break()
                self._kickout(sfx, manager, callouts=callouts)
                # Referee separates both wrestlers cleanly inward off the ropes so rope-break loops don't repeat!
                inward_x = 1.0 if self.victim.x < 640.0 else -1.0
                inward_y = 1.0 if self.victim.y < 364.0 else -1.0
                self.victim.x += inward_x * 46.0
                self.victim.y = max(ring.min_y + 28.0, min(ring.max_y - 28.0, self.victim.y + inward_y * 16.0))
                self.actor.x += inward_x * 58.0
                self.actor.y = self.victim.y
                if manager.telemetry is not None:
                    manager.telemetry.rope_breaks += 1
                if getattr(manager, "commentary", None) is not None:
                    manager.commentary.trigger("rope_break", a=self.actor.name, b=self.victim.name, priority=64, crowd_fx=crowd_fx)
                manager.flash_banner("FOOT ON THE ROPES — ROPE BREAK!", 1.15)
                callouts.append(FloatingCallout("ROPE BREAK!", self.anchor_x, self.anchor_y - 110.0, (124, 214, 255)))
                return 0.0, 0.0

            # Sprint 2: Heel Dirty Pin Ref-Catch Check (between 1 and 2 count when Ref is watching!)
            if (
                self.dirty_pin
                and not self.dirty_pin_checked
                and self.pin_count >= 1
                and self.timer >= PIN_COUNT_1_TIME + 0.55
            ):
                self.dirty_pin_checked = True
                dq_mode = manager.rules.dq_enabled and manager.match_mode in ("SINGLES", "TAG TEAM")
                if dq_mode and ref is not None and ref.is_watching(self.actor.x, self.actor.y) and self.rng.random() < 0.52:
                    w_cnt = ref.dq_warnings.get(id(self.actor), 0) + 1
                    ref.dq_warnings[id(self.actor)] = w_cnt
                    sfx.play("ref_whistle", x=ref.x)
                    sfx.play("crowd_boo")
                    if getattr(manager, "commentary", None) is not None:
                        manager.commentary.trigger(
                            "dirty_pin_caught", a=self.actor.name, b=self.victim.name, move=self.dirty_pin_label,
                            priority=78, crowd_fx=crowd_fx, a_align=getattr(self.actor, "alignment", "heel"),
                        )
                    if w_cnt >= 2:
                        sfx.play_bell_finish()
                        sfx.set_mode("victory")
                        self.match_winner = self.victim
                        self.match_loser = self.actor
                        self.victory_banner = f"DISQUALIFICATION!!  {self.victim.name} WINS!"
                        callouts.append(FloatingCallout("DQ!! CAUGHT CHEATING!", self.actor.x, self.actor.y - 130.0, (255, 86, 72)))
                        self.done = True
                        return 0.14, 6.0
                    self._kickout(sfx, manager, was_sub=False, callouts=callouts)
                    manager.flash_banner(f"REF CAUGHT {self.dirty_pin_label}! WARNING ({w_cnt}/2)!", 1.25)
                    callouts.append(FloatingCallout("CAUGHT CHEATING!!", ref.x, ref.y - 108.0, (255, 186, 72)))
                    return 0.08, 4.0

            if (
                self.timer >= PIN_SPIRIT_TIME
                and not self.spirit_triggered
                and self.victim.fighting_spirit > 0
                and self.victim.damage < 90.0
                and self.victim.finisher_stun_timer <= 0.0
            ):
                self.victim.fighting_spirit -= 1
                self.spirit_triggered = True
                self._kickout(sfx, manager, was_sub=False, callouts=callouts, spirit=True)
                return 0.14, 6.5

            # WRC16.3: 3-act kick-out pacing — worn wrestlers hold until after the 2-count for true 2.9 near-falls,
            # and early-match pins (< 90 s without finisher stun) show natural babyface/heel resilience.
            min_cpu_wait = 1.25 if self.victim.damage < 40.0 else (2.58 if self.victim.damage < 65.0 else 2.95)
            if not self.is_human(self.victim) and self.pin_lockout <= 0.0 and self.timer >= min_cpu_wait:
                if not self.cpu_kick_attempted_pass and (self.pin_zone_lo - 0.07 <= self.pin_cursor <= self.pin_zone_hi + 0.07):
                    self.cpu_kick_attempted_pass = True
                    dmg_f = self.victim.damage / 100.0
                    acc = max(0.14, 0.98 - (dmg_f ** 1.8) * CPU_KICKOUT_DMG_WEIGHT)
                    if self.victim.damage >= 99.0:
                        acc = min(acc, 0.22)
                    if float(getattr(manager, "elapsed_s", 0.0)) < 120.0 and self.victim.damage < 88.0 and self.victim.finisher_stun_timer <= 0.0:
                        acc = max(acc, 0.92)
                    if self.victim.finisher_stun_timer > 0.0:
                        acc *= 0.38
                    if self.rng.random() < acc:
                        self.pin_cursor = max(self.pin_zone_lo + 0.01, min(self.pin_zone_hi - 0.01, self.pin_cursor))
                    else:
                        self.pin_cursor = max(0.02, self.pin_zone_lo - 0.05) if self.pin_cursor < 0.5 else min(0.98, self.pin_zone_hi + 0.05)
                    self.attempt_timed_escape(sfx, manager, was_sub=False, callouts=callouts)
                    if self.done:
                        return 0.0, 0.0

            new_count = (
                3 if self.timer >= PIN_COUNT_3_TIME else (
                    2 if self.timer >= PIN_COUNT_2_TIME else (
                        1 if self.timer >= PIN_COUNT_1_TIME else 0
                    )
                )
            )
            if new_count > self.pin_count and new_count <= 3:
                self.pin_count = new_count
                ref.trigger_slap()
                ring.trigger_mat_bounce(55.0)
                if self.pin_count < 3:
                    sfx.play(f"count_{self.pin_count}", x=ref.x)
                    if self.pin_count == 2:
                        sfx.play("crowd_ooh", volume=0.65)
                    manager.flash_banner(f"{self.pin_count}!", 0.78)
                    callouts.append(FloatingCallout(f"{self.pin_count}!", ref.x, ref.y - 80.0, (255, 240, 112)))
                    return 0.08, 4.0
                else:
                    sfx.play("count_3", x=ref.x)
                    sfx.play_bell_finish()
                    is_heel_w = (getattr(self.actor, "alignment", "face") == "heel")
                    if is_heel_w or self.dirty_pin:
                        sfx.play("crowd_boo")
                        sfx.play_crowd_pop(0.65)
                    else:
                        sfx.play_crowd_pop(1.0)
                    sfx.set_mode("victory")
                    self.match_winner = self.actor
                    self.match_loser = self.victim
                    self.victory_banner = (
                        f"HEEL STEAL!!  {self.actor.name} WINS ({self.dirty_pin_label})!"
                        if self.dirty_pin
                        else f"1 - 2 - 3!  {self.actor.name} WINS!"
                    )
                    fdir = 1.0 if self.actor.facing == "R" else -1.0
                    self.actor.x = self.anchor_x - fdir * 48.0
                    self.actor.y = self.anchor_y
                    self.victim.x = self.anchor_x + fdir * 22.0
                    self.victim.y = self.anchor_y
                    self.actor.start_state("celebrate")
                    self.victim.start_state("down")
                    self.victim.down_duration = 999.0
                    self.done = True
                    return 0.18, 7.0
            return 0.0, 0.0

        if self.kind == "grapple" and self.p1 is not None and self.p2 is not None:
            left_w, right_w = (self.p1, self.p2) if (self.p1.x <= self.p2.x if self.grapple_stance == "rear" else self.p1.facing == "R") else (self.p2, self.p1)
            half_sep = self.lockup_sep * 0.5

            if self.phase == "approach":
                self.timer += dt
                # Physical 2-beat Collar-and-Elbow Chest Clash & Elastic Bounce-Back!
                # Direct chest grabs snap in faster (0.11s); bounded approach-assist grabs show a clear 0.165s step-in!
                clash_t = self.approach_clash_t
                settle_t = self.approach_dur
                s_l = self.start_p1 if left_w is self.p1 else self.start_p2
                s_r = self.start_p2 if right_w is self.p2 else self.start_p1
                if self.timer <= clash_t:
                    u = min(1.0, self.timer / clash_t)
                    ease = u * u
                    # Drive inward slightly past neutral sep into tight chest-clash compression!
                    clash_half = half_sep * 0.72
                    left_w.x = s_l[0] + ((self.anchor_x - clash_half) - s_l[0]) * ease
                    left_w.y = s_l[1] + (self.anchor_y - s_l[1]) * ease
                    right_w.x = s_r[0] + ((self.anchor_x + clash_half) - s_r[0]) * ease
                    right_w.y = s_r[1] + (self.anchor_y - s_r[1]) * ease
                    if "grapple_reach" in left_w.anims and "grapple_reach" in right_w.anims:
                        left_w.pose_override = "grapple_reach"
                        right_w.pose_override = "grapple_reach"
                    elif "grapple_tug" in left_w.anims and "grapple_tug" in right_w.anims:
                        left_w.pose_override = "grapple_tug"
                        right_w.pose_override = "grapple_tug"
                        left_w.tug_idx = min(14, int(7 + ease * 5))
                        right_w.tug_idx = min(14, int(7 + ease * 5))
                    return 0.0, 0.0
                else:
                    sh_t, sh_m = 0.0, 0.0
                    if not self.lockup_clashed:
                        self.lockup_clashed = True
                        sfx.play("lockup", x=self.anchor_x)
                        fx_factory(sparks, waves, dusts, self.anchor_x, self.anchor_y, heavy=False)
                        sh_t, sh_m = 0.07, 3.5
                    u = min(1.0, (self.timer - clash_t) / (settle_t - clash_t))
                    # Elastic spring rebound: 0.72 -> 1.08 overshoot -> 1.00 settled lockup!
                    rebound = 1.0 - 0.28 * math.exp(-5.0 * u) * math.cos(u * math.pi * 1.45)
                    cur_half = half_sep * rebound
                    self.anchor_x, self.anchor_y, _ = clamp_interaction_anchor(
                        self.anchor_x, self.anchor_y, -cur_half, cur_half,
                        getattr(left_w, "body_rx", 30.0), getattr(right_w, "body_rx", 30.0),
                        ring, left_w.outside_ring,
                    )
                    left_w.x = self.anchor_x - cur_half
                    right_w.x = self.anchor_x + cur_half
                    left_w.y = self.anchor_y
                    right_w.y = self.anchor_y + 1.0
                    if "grapple_lock" in left_w.anims and "grapple_lock" in right_w.anims and u >= 0.45:
                        left_w.pose_override = "grapple_lock"
                        right_w.pose_override = "grapple_lock"
                    elif "grapple_tug" in left_w.anims and "grapple_tug" in right_w.anims:
                        left_w.pose_override = "grapple_tug"
                        right_w.pose_override = "grapple_tug"
                        b_idx = max(0, min(14, int(round(7 - (rebound - 1.0) * 28.0))))
                        left_w.tug_idx = b_idx
                        right_w.tug_idx = b_idx
                    if u >= 1.0 and self.grapple_mode == sim_grapple.SIM_MODE:
                        sim_grapple.begin_tie(self, manager)
                        return sh_t, sh_m
                    if u >= 1.0:
                        self.phase = "mash"
                        self.timer = 2.20 if self.grapple_mode == "MASH" else TIMING_CONTEST_DURATION
                        self.mash_elapsed = 0.0
                        self.p1_last_tap_t = -1.0
                        self.p2_last_tap_t = -1.0
                        self._pending_contest_inputs.clear()
                        self.timing_cursor = 0.0
                        self.timing_dir = 1.0
                        self.timing_p1_lock = None
                        self.timing_p2_lock = None
                        self.timing_first_lock_t = None
                        # Sample per-contest CPU timing accuracy around 0.50 scaled by difficulty & damage (zero robotic ties!)
                        prof = get_ai_profile(getattr(manager, "ai_difficulty", "NORMAL"))
                        err_span_1 = (0.06 + 0.24 * (self.p1.damage / 100.0)) * prof.timing_err_scale
                        err_span_2 = (0.06 + 0.24 * (self.p2.damage / 100.0)) * prof.timing_err_scale
                        self.ai_timing_target_1 = max(0.08, min(0.92, 0.50 + self.rng.uniform(-err_span_1, err_span_1)))
                        self.ai_timing_target_2 = max(0.08, min(0.92, 0.50 + self.rng.uniform(-err_span_2, err_span_2)))
                        self.push_pos = 0.0
                        self.push_vel = 0.0
                        self.clinch_squeeze = 3.0
                        self.needle_vis = self.meter
                        if crowd_fx is not None and hasattr(crowd_fx, "trigger_commentator"):
                            crowd_fx.trigger_commentator("point", 1.10)
                    return sh_t, sh_m

            if self.phase == "tie":
                sim_grapple.update_tie(self, dt, sfx, manager, callouts)
                return 0.0, 0.0

            if self.phase == "mash":
                self.timer -= dt
                self.mash_elapsed += dt
                if self.softener_cd > 0.0:
                    self.softener_cd = max(0.0, self.softener_cd - dt)
                if self.softener_anim_t > 0.0:
                    self.softener_anim_t = max(0.0, self.softener_anim_t - dt)
                # Smooth spring-damped crimson needle tracking inside brushed-steel capsule
                self.needle_vis += (self.meter - self.needle_vis) * min(1.0, dt * 18.0)

                # Advance accessible TIMING sweet-spot cursor smoothly across [0..1]
                if self.grapple_mode == "TIMING":
                    self.timing_cursor += self.timing_dir * self.timing_speed * dt
                    if self.timing_cursor >= 1.0:
                        self.timing_cursor = 1.0
                        self.timing_dir = -1.0
                    elif self.timing_cursor <= 0.0:
                        self.timing_cursor = 0.0
                        self.timing_dir = 1.0

                # Live Mid-Clinch Interactivity: Directional Steering + Guard Edge (Clinch Knee / Shove-Off!)
                c1 = controls_map.get(id(self.p1), (0.0, 0.0, False)) if controls_map else (0.0, 0.0, False)
                c2 = controls_map.get(id(self.p2), (0.0, 0.0, False)) if controls_map else (0.0, 0.0, False)
                mx1, my1, blk1 = c1
                mx2, my2, blk2 = c2
                if blk1 and not self.guard_prev_p1:
                    if self.meter > 0.12:
                        self._do_clinch_softener(self.p1, self.p2, sfx, manager, sparks, waves, dusts, callouts, fx_factory, crowd_fx=crowd_fx)
                    else:
                        if self._attempt_shove_off(self.p1, self.p2, sfx, manager, callouts=callouts):
                            return 0.06, 3.0
                if blk2 and not self.guard_prev_p2 and not self.done:
                    if -self.meter > 0.12:
                        self._do_clinch_softener(self.p2, self.p1, sfx, manager, sparks, waves, dusts, callouts, fx_factory, crowd_fx=crowd_fx)
                    else:
                        if self._attempt_shove_off(self.p2, self.p1, sfx, manager, callouts=callouts):
                            return 0.06, 3.0
                self.guard_prev_p1 = bool(blk1)
                self.guard_prev_p2 = bool(blk2)

                # Weighted Directional Clinch Steering: winner physically walks/drives the locked pair across the ring!
                w1 = max(0.15, min(0.85, 0.50 + 0.40 * self.meter))
                w2 = 1.0 - w1
                steer_vx = (mx1 * w1 + mx2 * w2) * 118.0
                steer_vy = (my1 * w1 + my2 * w2) * 78.0
                if abs(steer_vx) > 2.0 or abs(steer_vy) > 2.0:
                    self.anchor_x += steer_vx * dt
                    self.anchor_y += steer_vy * dt

                sign = 1.0 if left_w is self.p1 else -1.0
                target_push = self.meter * 26.0 * sign
                # Spring-damper shoulder-drive physics: wrestlers visibly bump & drive into each other!
                accel = 190.0 * (target_push - self.push_pos) - 16.0 * self.push_vel
                self.push_vel += accel * dt
                self.push_pos += self.push_vel * dt
                self.clinch_squeeze = max(0.0, self.clinch_squeeze - 38.0 * dt)

                wave = math.sin(self.timer * 15.0)
                cur_half = max(half_sep * 0.88, half_sep - self.clinch_squeeze * 0.35)
                des_ax = self.anchor_x + self.push_pos
                clamped_ax, clamped_ay, hit_wall = clamp_interaction_anchor(
                    des_ax, self.anchor_y, -cur_half, cur_half,
                    getattr(left_w, "body_rx", 30.0), getattr(right_w, "body_rx", 30.0),
                    ring, left_w.outside_ring,
                )
                self.anchor_y = clamped_ay
                if hit_wall in ("left", "right"):
                    self.anchor_x = clamped_ax - self.push_pos
                if hit_wall in ("left", "right") and abs(self.push_vel) > 65.0:
                    if ring.steel_cage:
                        ring.trigger_cage_shake(18.0)
                        sfx.play("cage_clang", x=clamped_ax)
                    else:
                        ring.trigger_rope_bounce(hit_wall, 24.0)
                        sfx.play("rope", x=clamped_ax)
                    self.push_vel *= -0.45

                # Interactive Corner Drive: steering opponent into any turnbuckle crashes them into the pads!
                if (
                    not self.corner_slammed_in_clinch
                    and not left_w.outside_ring
                    and abs(self.meter) >= 0.20
                    and math.hypot(steer_vx, steer_vy) > 35.0
                ):
                    lead_w = self.p1 if self.meter >= 0.0 else self.p2
                    trail_w = self.p2 if lead_w is self.p1 else self.p1
                    trail_x = (clamped_ax + cur_half) if trail_w is right_w else (clamped_ax - cur_half)
                    corner_hit = ring.nearest_corner(trail_x, clamped_ay)
                    if corner_hit is not None:
                        self.corner_slammed_in_clinch = True
                        trail_w.damage = min(100.0, trail_w.damage + trail_w.sim_dmg_scale * (3.5))
                        trail_w.hit_flash = 0.14
                        sgn_l = 1.0 if lead_w is self.p1 else -1.0
                        self.meter = max(-1.0, min(1.0, self.meter + 0.22 * sgn_l))
                        ring.trigger_rope_bounce("left" if trail_x < 640.0 else "right", 36.0)
                        sfx.play("corner_crash", x=trail_x)
                        sfx.play("impact_grunt_heavy", x=trail_w.x)
                        fx_factory(sparks, waves, dusts, trail_x, clamped_ay - 36.0, heavy=True)
                        if callouts is not None:
                            callouts.append(FloatingCallout("CORNER DRIVE!!", clamped_ax, clamped_ay - 124.0, (255, 214, 72)))
                        if crowd_fx is not None:
                            crowd_fx.trigger_pop(0.55)
                            if hasattr(crowd_fx, "trigger_commentator"):
                                crowd_fx.trigger_commentator("shock", 1.15)

                # Stepped boot-shift sway while actively walking/steering the clinch
                step_bob = (math.sin(self.mash_elapsed * 20.0) * 2.2) if math.hypot(steer_vx, steer_vy) > 25.0 else 0.0
                left_w.x = clamped_ax - cur_half + wave * 1.1 + step_bob
                right_w.x = clamped_ax + cur_half + wave * 1.1 + step_bob
                left_w.y = clamped_ay
                right_w.y = clamped_ay + 1.0

                if self.softener_anim_t > 0.0 and self.softener_actor is not None:
                    atk_s = self.softener_actor
                    vic_s = self.p2 if atk_s is self.p1 else self.p1
                    atk_s.pose_override = "clinch_knee" if "clinch_knee" in atk_s.anims else "grapple_push"
                    vic_s.pose_override = "gut_hit" if "gut_hit" in vic_s.anims else "hit"
                elif self.grapple_stance == "rear":
                    lead_r = self.p1 if self.p1.facing == self.p2.facing and ((self.p2.x - self.p1.x) * (1.0 if self.p1.facing == "R" else -1.0) >= 0) else self.p2
                    vic_r = self.p2 if lead_r is self.p1 else self.p1
                    lead_r.pose_override = "grapple_waistlock" if "grapple_waistlock" in lead_r.anims else ("grapple_push" if "grapple_push" in lead_r.anims else "grapple")
                    vic_r.pose_override = "waistlock_vic" if "waistlock_vic" in vic_r.anims else "gut_hit"
                elif abs(self.meter) >= 0.62 and "grapple_hold_dom" in self.p1.anims and "grapple_headlock_vic" in self.p2.anims:
                    # Dominant Control Hold cue (Tier 2+ Slam/Heavy territory!): winner locks Front Headlock!
                    dom_w = self.p1 if self.meter >= 0.0 else self.p2
                    vic_w = self.p2 if dom_w is self.p1 else self.p1
                    dom_w.pose_override = "grapple_hold_dom"
                    vic_w.pose_override = "grapple_headlock_vic"
                elif "grapple_tug" in self.p1.anims and "grapple_tug" in self.p2.anims:
                    vel_lean = max(-0.45, min(0.45, (self.push_vel * sign) / 220.0))
                    p1_drive = max(-1.0, min(1.0, self.meter + vel_lean + wave * 0.20))
                    p2_drive = max(-1.0, min(1.0, -self.meter - vel_lean - wave * 0.20))
                    self.p1.pose_override = "grapple_tug"
                    self.p2.pose_override = "grapple_tug"
                    self.p1.tug_idx = int(round((p1_drive + 1.0) * 7.0))
                    self.p2.tug_idx = int(round((p2_drive + 1.0) * 7.0))
                else:
                    beat = int(self.timer * 9.0) % 2
                    p1_winning = self.meter >= 0.08
                    p2_winning = self.meter <= -0.08
                    self.p1.pose_override = ("grapple_push" if beat == 0 else "grapple_low") if p1_winning else ("grapple_brace" if p2_winning else ("grapple_push" if beat == 0 else "grapple"))
                    self.p2.pose_override = ("grapple_push" if beat == 0 else "grapple_low") if p2_winning else ("grapple_brace" if p1_winning else ("grapple" if beat == 0 else "grapple_push"))

                # Independent CPU contest input calibrated on the EXACT SAME rules (MASH or TIMING) & AI difficulty!
                prof_ai = get_ai_profile(getattr(manager, "ai_difficulty", "NORMAL"))
                cpu_batch: list[tuple] = []
                for w_cpu, w_opp_c, attr, lock_attr, tgt_attr in (
                    (self.p1, self.p2, "ai_mash_timer_1", "timing_p1_lock", "ai_timing_target_1"),
                    (self.p2, self.p1, "ai_mash_timer_2", "timing_p2_lock", "ai_timing_target_2"),
                ):
                    if not self.is_human(w_cpu):
                        if self.grapple_mode == "TIMING":
                            if getattr(self, lock_attr) is None and self.mash_elapsed >= 0.14:
                                tgt_c = getattr(self, tgt_attr)
                                if abs(self.timing_cursor - tgt_c) <= 0.032:
                                    b_ai, sx_ai, sy_ai = choose_ai_grapple_button(
                                        w_cpu, w_opp_c,
                                        stance=self.grapple_stance,
                                        grapple_loadout_mode=getattr(manager, "grapple_loadout_mode", "CLASSIC"),
                                        match_mode=manager.match_mode,
                                        rules=manager.rules,
                                        ref=ref,
                                        anchor_x=self.anchor_x,
                                        rng=self.rng,
                                    )
                                    cpu_batch.append((w_cpu, b_ai, sx_ai, sy_ai))
                        else:
                            t_rem = getattr(self, attr) - dt
                            if t_rem <= 0.0:
                                nxt = self.rng.uniform(prof_ai.mash_min_s, prof_ai.mash_max_s)
                                setattr(self, attr, nxt)
                                b_ai, sx_ai, sy_ai = choose_ai_grapple_button(
                                    w_cpu, w_opp_c,
                                    stance=self.grapple_stance,
                                    grapple_loadout_mode=getattr(manager, "grapple_loadout_mode", "CLASSIC"),
                                    match_mode=manager.match_mode,
                                    rules=manager.rules,
                                    ref=ref,
                                    anchor_x=self.anchor_x,
                                    rng=self.rng,
                                )
                                cpu_batch.append((w_cpu, b_ai, sx_ai, sy_ai))
                            else:
                                setattr(self, attr, t_rem)
                if cpu_batch:
                    self._apply_contest_batch(cpu_batch, sfx, manager, callouts=callouts)
                    if self.phase != "mash" or self.done:
                        return 0.0, 0.0

                # Accessible TIMING contest resolution after sync reaction window or timeout
                if self.grapple_mode == "TIMING":
                    if self.timing_first_lock_t is not None and (self.mash_elapsed - self.timing_first_lock_t) >= TIMING_SYNC_GRACE:
                        self._resolve_timing_contest(sfx, manager, callouts=callouts)
                        return 0.0, 0.0
                    if self.timer <= 0.0:
                        self._resolve_timing_contest(sfx, manager, callouts=callouts)
                        return 0.0, 0.0
                    return 0.0, 0.0

                # MASH timeout: clear stalemate shove-off if dead even (eliminates P1 tie bias!)
                if self.timer <= 0.0:
                    if abs(self.meter) < GRAPPLE_STALEMATE_MARGIN:
                        self._break_stalemate(sfx, manager, callouts=callouts)
                    elif self.meter > 0.0:
                        self._enter_choose(self.p1, self.p2)
                    else:
                        self._enter_choose(self.p2, self.p1)
                return 0.0, 0.0

            if self.phase == "choose":
                self.timer -= dt
                if self.choose_guard > 0.0:
                    self.choose_guard = max(0.0, self.choose_guard - dt)
                if self.winner is not None and self.loser is not None:
                    self.winner.pose_override = "grapple_hold_dom" if "grapple_hold_dom" in self.winner.anims else "grapple_push"
                    self.loser.pose_override = "grapple_headlock_vic" if "grapple_headlock_vic" in self.loser.anims else "grapple_brace"
                if self.winner is not None and not self.is_human(self.winner) and self.timer <= 0.72:
                    ai_btn, ai_sx, ai_sy = choose_ai_grapple_button(
                        self.winner, self.loser,
                        stance=self.grapple_stance,
                        grapple_loadout_mode=getattr(manager, "grapple_loadout_mode", "CLASSIC"),
                        match_mode=manager.match_mode,
                        rules=manager.rules,
                        ref=ref,
                        anchor_x=self.anchor_x,
                        rng=self.rng,
                    )
                    ai_mv = self._resolve_grapple_choice(ai_btn, ai_sx, ai_sy, self.winner, self.loser, manager)
                    self.start_throw(ai_mv, sfx, manager, whip_dir=ai_sx, callouts=callouts, input_btn=ai_btn)
                    return 0.0, 0.0
                if self.timer <= 0.0:
                    fallback_mv = self._resolve_grapple_choice("A", 0.0, 0.0, self.winner, self.loser, manager)
                    self.start_throw(fallback_mv, sfx, manager, callouts=callouts, input_btn="A")
                return 0.0, 0.0

            if self.phase == "throw":
                assert self.winner is not None and self.loser is not None
                w, v = self.winner, self.loser
                # Active defender Skill Reversal via Guard (LT/Shift) rising edge in opening window!
                rev_win_v = trait_skill_reversal_window(getattr(v, "trait", ""))
                if self.move_name == "SNAP SUPLEX":
                    rev_win_v = min(rev_win_v, get_pack03_reversal_window_ticks(self.move_name) / float(REFERENCE_TICK_RATE))
                if controls_map is not None and not self.impact_fired and not self.defender_released and self.timer < rev_win_v:
                    _, _, blk_v = controls_map.get(id(v), (0.0, 0.0, False))
                    prev_v = self.guard_prev_p1 if v is self.p1 else self.guard_prev_p2
                    if blk_v and not prev_v:
                        if self._attempt_skill_reversal(sfx, manager, callouts=callouts, crowd_fx=crowd_fx):
                            return 0.08, 4.5
                    if v is self.p1:
                        self.guard_prev_p1 = bool(blk_v)
                    else:
                        self.guard_prev_p2 = bool(blk_v)
                fdir = 1.0 if w.facing == "R" else -1.0

                # =============================================================
                #  STEP-1 TICK-AUTHORED PAIRED FRONT-GRAPPLE CONTROLLER (60 Hz)
                #  Exact tick timing, anchor alignment, single-hit impact damage
                #  at impact tick, secondary landing SFX (0 dmg), & t=18 whip release!
                # =============================================================
                tick_spec = get_tick_move_spec(self.move_name)
                if tick_spec is not None:
                    cur_tick = int(self.timer * REFERENCE_TICK_RATE + 1e-6)
                    self.move_tick = cur_tick

                    # Advance authoritative move clock after sampling current tick so Tick 0 executes immediately!
                    self.timer += dt
                    next_tick = int(self.timer * REFERENCE_TICK_RATE + 1e-6)

                    # Fire tick-indexed SFX cues exactly once (skip primary, secondary & multi-impact ticks handled below)
                    multi_t_set = {mt[0] for mt in tick_spec.multi_impact_ticks}
                    for s_idx, (cue_t, cue_sfx) in enumerate(tick_spec.sfx_ticks):
                        if cur_tick >= cue_t and s_idx not in self.fired_sfx_cues:
                            self.fired_sfx_cues.add(s_idx)
                            if (
                                cue_t != tick_spec.primary_impact_tick
                                and cue_t != tick_spec.secondary_landing_tick
                                and cue_t not in multi_t_set
                            ):
                                sfx.play(cue_sfx, x=self.anchor_x)

                    # Early defender release (e.g. Irish Whip tick 18 -> native independent `rope_run`!)
                    if (
                        tick_spec.defender_release_tick is not None
                        and cur_tick >= tick_spec.defender_release_tick
                        and not self.defender_released
                    ):
                        self.defender_released = True
                        v.z = 0.0
                        v.vz = 0.0
                        v.rope_dir = fdir
                        v.whipped_run = True
                        v.whipped_by = w
                        v.facing = "R" if fdir > 0 else "L"
                        v.start_state("rope_run")
                        v.vx = fdir * 440.0 * v.speed_mult
                        v.vy = 0.0
                        v.clamp_to_ring(ring, sfx)

                    mf, row, grip_fu = evaluate_tick_move_frame(
                        self.move_name,
                        min(cur_tick, tick_spec.end_tick - 1),
                        atk_h_scale=w.standing_h,
                        vic_h_scale=v.standing_h,
                        atk_anims=w.anims,
                        vic_anims=v.anims,
                        atk_facing=w.facing,
                    )
                    if (
                        self.move_name == "SCOOP POWERSLAM"
                        and 16 <= cur_tick <= 23
                        and can_execute_pack03_lift(getattr(w, "weight_class", "heavy"), getattr(v, "weight_class", "heavy"), self.move_name)[1]
                    ):
                        mf.atk_pose = "pslam_strain_hold"
                    elif (
                        self.move_name == "GERMAN SUPLEX"
                        and get_german_suplex_variant(getattr(w, "roster_id", ""), getattr(w, "ai_style", "")) == "germ_release"
                    ):
                        if 28 <= cur_tick <= 42:
                            mf.atk_pose = "germ_release"
                        if cur_tick >= 33:
                            mf.vic_dx -= 16.0
                    elif self.move_name == "BELLY-TO-BELLY SUPLEX" and self.is_running_counter and cur_tick <= 10:
                        mf.atk_pose = "b2b_catch_brace"
                    elif self.move_name == "STINGER SPLASH" and get_corner_splash_branch(w) == "CORNER AVALANCHE":
                        if cur_tick <= 21:
                            mf.atk_pose = "cavalanche_charge"
                            mf.atk_z = min(mf.atk_z, 14.0)
                        elif cur_tick <= 28:
                            mf.atk_pose = "cavalanche_crush"
                            mf.atk_z = min(mf.atk_z, 10.0)
                    elif self.move_name == "TOMBSTONE PILEDRIVER" and self.tombstone_pin_armed and cur_tick >= 60:
                        mf.atk_pose = "tomb_pin_cross"
                    elif self.move_name == "SWEET CHIN MUSIC" and is_scm_exhausted(w) and 44 <= cur_tick <= 53:
                        mf.atk_pose = "scm_exhaust_drop"
                    def_owned = row.defender_owned and not self.defender_released
                    blend = min(1.0, (cur_tick + 1) / 3.0) if cur_tick < 3 else 1.0
                    hit_wall = self._apply_move_state(w, v, mf, ring=ring, blend=blend, defender_owned=def_owned)
                    # Pack 07 3-Actor Tag Team Partner Choreography (Double Clothesline / Hart Attack!)
                    if self.partner is not None:
                        pf = evaluate_tag_partner_frame(self.move_name, min(cur_tick, tick_spec.end_tick - 1))
                        if pf is not None:
                            p_pose, p_df, p_du, p_dl, p_same = pf
                            self.partner.pose_override = p_pose
                            self.partner.pose_angle = 0
                            self.partner.x = self.anchor_x + fdir * p_df
                            self.partner.y = self.anchor_y + p_dl
                            self.partner.z = max(0.0, p_du)
                            self.partner.facing = w.facing if p_same else ("L" if w.facing == "R" else "R")
                    if grip_fu is not None:
                        self.last_grip_world = (self.anchor_x + fdir * grip_fu[0], self.anchor_y, grip_fu[1])
                    else:
                        self.last_grip_world = None
                    if def_owned:
                        self._emit_vic_trail(dt, w, v, mf, trails)

                    # Environmental Steel Cage Wall Slam bonus (unified episode ownership via env_collision!)
                    if (
                        def_owned
                        and ring.steel_cage
                        and hit_wall in ("left", "right", "top", "bottom")
                        and not self.cage_wall_slammed
                        and cur_tick >= int(tick_spec.end_tick * 0.45)
                    ):
                        from env_collision import record_throw_cage_impact
                        self.cage_wall_slammed = True
                        ev_cage = record_throw_cage_impact(v, hit_wall, ring, sfx, attacker=w)
                        if ev_cage is not None:
                            sfx.play("crowd_ooh")
                            fx_factory(sparks, waves, dusts, v.x, v.y, heavy=True)
                            callouts.append(FloatingCallout("CAGE WALL CRASH!!", v.x, v.y - 122.0, (118, 198, 255)))

                    sh_ret_t, sh_ret_m = 0.0, 0.0

                    # Exact Primary Impact Event (Damage + VFX + SFX fire ONCE at spec impact tick!)
                    if (
                        tick_spec.primary_impact_tick is not None
                        and cur_tick >= tick_spec.primary_impact_tick
                        and not self.impact_fired
                    ):
                        self.impact_fired = True
                        mdef = MOVE_DEFS[self.move_name]
                        is_standing_strike = (self.move_name in match_flow.STANDING)
                        is_critical_finisher = (mdef.get("tier") == "critical")
                        is_signature_finisher = (mdef.get("tier") == "finisher")
                        is_foul = bool(mdef.get("is_foul", False))
                        if is_foul:
                            dq_active = bool(manager.rules.dq_enabled and manager.match_mode in ("SINGLES", "TAG TEAM"))
                            foul_res = resolve_foul_impact(self.move_name, w, v, ref, dq_enabled=dq_active)
                            if foul_res["sfx"] == "ref_whistle":
                                sfx.play("ref_whistle", x=ref.x if ref is not None else self.anchor_x)
                                sfx.play("crowd_boo")
                                if getattr(manager, "commentary", None) is not None:
                                    manager.commentary.trigger(
                                        "grapple_foul", a=w.name, b=v.name, move=self.move_name,
                                        priority=72, crowd_fx=crowd_fx, a_align=getattr(w, "alignment", "heel"),
                                    )
                                if foul_res["dq_triggered"]:
                                    sfx.play_bell_finish()
                                    sfx.set_mode("victory")
                                    self.match_winner = v
                                    self.match_loser = w
                                    self.victory_banner = f"DISQUALIFICATION!!  {v.name} WINS!"
                                    callouts.append(FloatingCallout("DQ!! FOUL IN FRONT OF REF!", w.x, w.y - 135.0, (255, 86, 72)))
                                    self.done = True
                                    return 0.14, 6.0
                                w_cnt = foul_res["dq_warning_count"]
                                manager.flash_banner(f"FOUL!! {self.move_name}! REF WARNING ({w_cnt}/2)", 1.05)
                                callouts.append(FloatingCallout(f"REF WARNING ({w_cnt}/2)!", ref.x if ref is not None else w.x, (ref.y if ref is not None else w.y) - 110.0, (255, 198, 72)))
                            elif foul_res["dirty_heel_bonus"] > 0.0:
                                w.add_momentum(foul_res["dirty_heel_bonus"])
                                sfx.play("crowd_boo")
                                callouts.append(FloatingCallout("DIRTY TRICK!!", v.x, v.y - 122.0, (255, 138, 92)))
                                if getattr(manager, "commentary", None) is not None:
                                    manager.commentary.trigger(
                                        "grapple_foul", a=w.name, b=v.name, move=self.move_name,
                                        priority=68, crowd_fx=crowd_fx, a_align=getattr(w, "alignment", "heel"),
                                    )
                        if not self.damage_applied:
                            self.damage_applied = True
                            base_mv_dmg = float(mdef.get("primary_dmg", mdef["dmg"]))
                            is_german_bridge = (
                                self.move_name == "GERMAN SUPLEX"
                                and get_german_suplex_variant(getattr(w, "roster_id", ""), getattr(w, "ai_style", "")) == "germ_bridge"
                            )
                            if self.move_name == "ARM DRAG" and self.is_running_counter:
                                base_mv_dmg += 0.6
                            elif self.move_name == "SCOOP POWERSLAM" and self.is_running_counter:
                                base_mv_dmg += 0.7
                            elif self.move_name == "BELLY-TO-BELLY SUPLEX" and self.is_running_counter:
                                base_mv_dmg += 0.6
                            elif is_german_bridge:
                                base_mv_dmg += 0.4
                            spd_w = float(mdef.get("speed_scale", 0.0))
                            pwr_w = float(mdef.get("power_scale", 1.0)) if spd_w > 0.0 else 1.0
                            stat_mult = (spd_w * getattr(w, "speed_mult", 1.0) + pwr_w * w.power_mult) if spd_w > 0.0 else w.power_mult
                            if self.move_name == "DOUBLE CLOTHESLINE":
                                p_pwr = getattr(self.partner, "power_mult", w.power_mult) if self.partner is not None else w.power_mult
                                stat_mult = 0.50 * (w.power_mult + p_pwr)
                            elif self.move_name == "HART ATTACK":
                                p_pwr = getattr(self.partner, "power_mult", w.power_mult) if self.partner is not None else w.power_mult
                                stat_mult = 0.55 * w.power_mult + 0.45 * p_pwr
                            elif self.move_name == "SCOOP POWERSLAM" and getattr(w, "weight_class", "heavy") in ("heavy", "super_heavy"):
                                stat_mult *= 1.08
                            elif self.move_name == "SAMOAN DROP" and getattr(w, "weight_class", "heavy") == "super_heavy":
                                stat_mult *= 1.10
                            elif self.move_name == "BELLY-TO-BELLY SUPLEX" and getattr(w, "weight_class", "heavy") == "super_heavy":
                                stat_mult *= 1.08
                            elif self.move_name == "FULL NELSON SLAM" and getattr(w, "weight_class", "heavy") in ("heavy", "super_heavy"):
                                stat_mult *= 1.10
                            elif self.move_name == "STINGER SPLASH" and get_corner_splash_branch(w) == "CORNER AVALANCHE":
                                stat_mult *= 1.12
                            eff_dmg = base_mv_dmg * stat_mult * getattr(v, "damage_taken_mult", 1.0)
                            v.damage = min(100.0, v.damage + v.sim_dmg_scale * (eff_dmg))
                            if self.move_name == "SUPERPLEX":
                                apply_superplex_self_sell(w, 2.2)
                            if hasattr(v, "apply_limb_wear"):
                                z_mv = "torso" if self.move_name == "LOU THESZ PRESS" else limb_zone_for_move(self.move_name, getattr(w, "ai_style", ""))
                                lw_map = mdef.get("limb_wear")
                                if isinstance(lw_map, dict) and lw_map:
                                    crossed = False
                                    for z_k, z_val in lw_map.items():
                                        if v.apply_limb_wear(z_k, float(z_val)):
                                            crossed = True
                                else:
                                    lw_delta = 2.0 if self.move_name == "LOU THESZ PRESS" else (
                                        max(12.0, eff_dmg * 1.8) if self.move_name == "HART ATTACK" else (
                                            max(11.0, eff_dmg * 1.8) if self.move_name == "SUPERPLEX" else (
                                                max(9.5, eff_dmg * 1.8) if self.move_name == "FROG SPLASH" else (
                                                    max(9.0, eff_dmg * 1.8) if self.move_name == "STINGER SPLASH" else (
                                                        max(8.0, eff_dmg * 2.0) if self.move_name == "GERMAN SUPLEX" else (
                                                            max(7.5, eff_dmg * 2.4) if self.move_name in ("RUNNING BULLDOG", "SAMOAN DROP", "FULL NELSON SLAM", "FLYING CROSSBODY", "DOUBLE CLOTHESLINE") else (
                                                                max(7.0, eff_dmg * 2.0) if self.move_name == "BELLY-TO-BELLY SUPLEX" else (
                                                                    max(6.5, eff_dmg * 2.0) if self.move_name in ("SCOOP POWERSLAM", "ATOMIC DROP") else (
                                                                        max(6.0, eff_dmg * 2.0) if self.move_name in ("SIDEWALK SLAM", "BACK DROP", "LOW BLOW") else (
                                                                            max(5.5, eff_dmg * 1.8) if self.move_name == "RUSSIAN LEG SWEEP" else (
                                                                                max(5.0, eff_dmg * 1.6) if self.move_name == "HAIR-PULL MAT SLAM" else (
                                                                                    max(4.5, eff_dmg * 1.5) if self.move_name == "SNAP SUPLEX" else (
                                                                                        max(4.0, eff_dmg * 1.5) if self.move_name == "EYE RAKE" else eff_dmg * 2.4
                                                                                    )
                                                                                )
                                                                            )
                                                                        )
                                                                    )
                                                                )
                                                            )
                                                        )
                                                    )
                                                )
                                            )
                                        )
                                    )
                                    crossed = v.apply_limb_wear(z_mv, lw_delta)
                                    if self.move_name == "SAMOAN DROP":
                                        v.apply_limb_wear("head", 1.5)
                                    elif self.move_name == "SNAP SUPLEX":
                                        v.apply_limb_wear("torso", 3.5)
                                    elif self.move_name == "ATOMIC DROP":
                                        v.apply_limb_wear("torso", 2.0)
                                    elif self.move_name == "RUSSIAN LEG SWEEP":
                                        v.apply_limb_wear("legs", 3.0)
                                    elif self.move_name == "FULL NELSON SLAM":
                                        v.apply_limb_wear("head", 2.0)
                                    elif self.move_name == "HAIR-PULL MAT SLAM":
                                        v.apply_limb_wear("torso", 3.5)
                                    elif self.move_name == "DOUBLE CLOTHESLINE":
                                        v.apply_limb_wear("head", 6.5)
                                if crossed and getattr(manager, "commentary", None) is not None:
                                    manager.commentary.trigger(
                                        "limb_work", a=w.name, b=v.name, move=z_mv.upper(),
                                        priority=62, cooldown=6.0, crowd_fx=crowd_fx,
                                        a_align=getattr(w, "alignment", "face"),
                                    )
                            v.since_hit_timer = 0.0
                            v.hit_flash = 0.16 if (is_signature_finisher or is_critical_finisher or self.move_name == "HART ATTACK") else 0.14
                            vic_mom_loss = (
                                -14.0 if self.move_name == "LOW BLOW" else (
                                    -6.0 if (is_signature_finisher or self.move_name == "EYE RAKE") else (
                                        -5.5 if is_critical_finisher else (-3.0 if is_standing_strike else -4.0)
                                    )
                                )
                            )
                            v.add_momentum(vic_mom_loss)
                            if is_signature_finisher:
                                f_z = finisher_limb_zone(self.move_name)
                                lw_f = v.limb_wear_for(f_z) if hasattr(v, "limb_wear_for") else 0.0
                                base_fin_stun = float(mdef.get("finisher_stun", 8.0))
                                v.finisher_stun_timer = max(getattr(v, "finisher_stun_timer", 0.0), base_fin_stun + limb_finisher_stun_bonus(lw_f))
                            elif self.move_name == "HART ATTACK":
                                v.finisher_stun_timer = max(getattr(v, "finisher_stun_timer", 0.0), 7.5)
                            elif is_critical_finisher:
                                # Meaningful finisher knockdown recovery weight without guaranteeing pinfall!
                                crit_stun = float(mdef.get("finisher_stun", 4.5))
                                v.finisher_stun_timer = max(getattr(v, "finisher_stun_timer", 0.0), crit_stun)
                            if is_signature_finisher:
                                pass  # Never refund attacker momentum right after spending 100% on a signature finisher!
                            elif not is_critical_finisher and not is_foul and getattr(manager, "commentary", None) is not None:
                                manager.commentary.trigger_throw(
                                    self.move_name, a=w.name, b=v.name,
                                    a_align=getattr(w, "alignment", "face"), crowd_fx=crowd_fx,
                                )
                            if is_signature_finisher:
                                pass
                            elif self.move_name == "ARM DRAG":
                                ad_mom = 9.0 if (self.is_running_counter and getattr(w, "alignment", "face") == "face") else 6.0
                                w.add_momentum(ad_mom)
                                if self.is_running_counter:
                                    sfx.play_crowd_pop(0.35)
                            elif self.move_name == "HIP TOSS":
                                w.add_momentum(5.5)
                            elif self.move_name == "SNAPMARE":
                                w.add_momentum(4.0)
                            elif self.move_name == "GERMAN SUPLEX":
                                w.add_momentum(13.0 if is_german_bridge else 11.0)
                                sfx.play_crowd_pop(0.75)
                            elif self.move_name == "SUPERPLEX":
                                w.add_momentum(14.0)
                            elif self.move_name == "FROG SPLASH":
                                w.add_momentum(12.0)
                            elif self.move_name == "FULL NELSON SLAM":
                                w.add_momentum(11.0)
                            elif self.move_name == "DOUBLE CLOTHESLINE":
                                w.add_momentum(10.0)
                                if self.partner is not None:
                                    self.partner.add_momentum(4.0)
                            elif self.move_name == "HART ATTACK":
                                pass  # Tag finisher consumes 50.0 momentum at trigger via execute_hart_attack_resources
                            elif self.move_name in ("RUNNING BULLDOG", "SCOOP POWERSLAM", "ATOMIC DROP", "BELLY-TO-BELLY SUPLEX", "FLYING CROSSBODY"):
                                w.add_momentum(9.0)
                            elif self.move_name in ("SIDEWALK SLAM", "SNAP SUPLEX", "RUSSIAN LEG SWEEP", "EYE RAKE", "HAIR-PULL MAT SLAM"):
                                w.add_momentum(8.0)
                            elif self.move_name == "BACK DROP":
                                w.add_momentum(7.0)
                            elif self.move_name in ("SAMOAN DROP", "STINGER SPLASH", "LOW BLOW"):
                                w.add_momentum(10.0)
                            elif self.move_name == "LOU THESZ PRESS":
                                w.add_momentum(5.0)
                            else:
                                w.add_momentum(
                                    6.5 if is_critical_finisher else (
                                        5.5 if self.move_name == "POWERBOMB" else (
                                            5.0 if self.move_name in ("PILEDRIVER", "SPINEBUSTER") else (
                                                4.5 if self.move_name in ("BACKBREAKER", "DDT", "VERTICAL SUPLEX", "SWINGING NECKBREAKER") else 3.5
                                            )
                                        )
                                    )
                                )
                            if is_standing_strike:
                                dz_add = 16.0 if self.move_name == "EYE RAKE" else 26.0
                                v.dizzy_meter = getattr(v, "dizzy_meter", 0.0) + dz_add * (1.0 + v.damage * 0.008)
                        manager.cam_zoom_punch = 0.09 if is_signature_finisher else (0.08 if is_critical_finisher else (0.035 if is_standing_strike else 0.06))
                        imp_x, imp_y = ((w.x + v.x) * 0.5, self.anchor_y) if is_standing_strike else (v.x, self.anchor_y)
                        if not is_standing_strike and wrestlers is not None and crowd_fx is not None:
                            check_throw_domino_hits(w, v, wrestlers, manager, ring, sfx, sparks, waves, dusts, crowd_fx, callouts, fx_factory)
                        if (not is_standing_strike) and v.outside_ring and ring.try_break_table(imp_x, imp_y):
                            sfx.play("table_break", x=imp_x)
                            sfx.play("crowd_ooh")
                            sfx.play_crowd_pop(1.0)
                            v.damage = min(100.0, v.damage + v.sim_dmg_scale * (8.5))
                            v.since_hit_timer = 0.0
                            manager.flash_banner("THROUGH THE ANNOUNCE TABLE!!", 1.45)
                            if manager.telemetry is not None:
                                manager.telemetry.table_breaks += 1
                                manager.telemetry.record_moment(f"{w.name} DRIVES {v.name} THROUGH THE ANNOUNCE TABLE!!", 96)
                            if getattr(manager, "commentary", None) is not None:
                                manager.commentary.trigger("table_break", a=w.name, b=v.name, move=self.move_name, priority=96, crowd_fx=crowd_fx)
                            if getattr(manager, "atmosphere", None) is not None:
                                manager.atmosphere.add_heat(30.0, force_chant="HOLY COW!!")
                            manager.queue_replay(f"{self.move_name} THROUGH THE TABLE!!")
                            fx_factory(sparks, waves, dusts, imp_x, imp_y, heavy=True)
                            sh_ret_t, sh_ret_m = 0.30, 15.0
                        elif (not is_standing_strike) and v.outside_ring and hasattr(ring, "near_steel_steps") and ring.near_steel_steps(imp_x, imp_y):
                            sfx.play("cage_clang", x=imp_x)
                            sfx.play("crowd_ooh")
                            sfx.play_crowd_pop(0.95)
                            v.damage = min(100.0, v.damage + v.sim_dmg_scale * (6.5))
                            v.since_hit_timer = 0.0
                            manager.flash_banner("CRASH INTO THE STEEL RING STEPS!!", 1.35)
                            if manager.telemetry is not None:
                                manager.telemetry.record_moment(f"{w.name} SLAMS {v.name} ONTO THE STEEL STEPS!!", 88)
                            if getattr(manager, "commentary", None) is not None:
                                manager.commentary.trigger("steel_steps", a=w.name, b=v.name, priority=88, crowd_fx=crowd_fx)
                            if getattr(manager, "atmosphere", None) is not None:
                                manager.atmosphere.add_heat(22.0)
                            fx_factory(sparks, waves, dusts, imp_x, imp_y, heavy=True)
                            callouts.append(FloatingCallout("STEEL STEPS CRASH!!", imp_x, imp_y - 108.0, (172, 214, 255)))
                            sh_ret_t, sh_ret_m = 0.26, 13.0
                        elif is_standing_strike:
                            if self.move_name == "ATOMIC DROP":
                                sfx.play("kick", x=imp_x)
                                sfx.play("impact_grunt_heavy", x=v.x)
                                sfx.play_crowd_pop(0.45)
                                fx_factory(sparks, waves, dusts, imp_x, imp_y - 54.0, heavy=False)
                                callouts.append(FloatingCallout("ATOMIC DROP!", imp_x, imp_y - 118.0, (255, 232, 92)))
                                sh_ret_t, sh_ret_m = 0.14, 7.5
                            elif self.move_name == "EYE RAKE":
                                sfx.play("punch_1", x=imp_x)
                                sfx.play("impact_grunt", x=v.x)
                                sfx.play("crowd_boo")
                                fx_factory(sparks, waves, dusts, imp_x, imp_y - 102.0 * w.standing_h, heavy=False)
                                callouts.append(FloatingCallout("EYE RAKE!", imp_x, imp_y - 118.0, (255, 168, 92)))
                                sh_ret_t, sh_ret_m = 0.09, 4.5
                            else:
                                sfx.play("punch_3", x=imp_x)
                                sfx.play("impact_grunt_heavy", x=v.x)
                                imp_fx_y = imp_y - 104.0 * w.standing_h
                                fx_factory(sparks, waves, dusts, imp_x, imp_fx_y, heavy=False)
                                callouts.append(FloatingCallout(f"{self.move_name}!", imp_x, imp_y - 118.0, (255, 232, 92)))
                                sh_ret_t, sh_ret_m = 0.11, 6.5
                        else:
                            heavy_cue = self.move_name in (
                                "BACKBREAKER", "DDT", "VERTICAL SUPLEX", "PILEDRIVER",
                                "POWERBOMB", "SPINEBUSTER", "SWINGING NECKBREAKER",
                                "RUNNING BULLDOG", "SCOOP POWERSLAM", "SIDEWALK SLAM", "SAMOAN DROP",
                                "GERMAN SUPLEX", "BELLY-TO-BELLY SUPLEX", "FULL NELSON SLAM",
                                "STINGER SPLASH", "DOUBLE CLOTHESLINE",
                            )
                            finisher_sfx = is_signature_finisher or is_critical_finisher or self.move_name in ("SUPERPLEX", "FROG SPLASH", "HART ATTACK")
                            _set_impact_weight(sfx, v)      # WRC10.2: the landing is layered by his weight
                            sfx.play(
                                "superkick" if mdef.get("kind") == "superkick" else (
                                    "slam_finisher" if finisher_sfx else (
                                        "punch_3" if self.move_name == "LOW BLOW" else (
                                            "slam_heavy" if heavy_cue else (
                                                "mat" if self.move_name == "SNAPMARE" else "slam"
                                            )
                                        )
                                    )
                                ),
                                x=imp_x,
                            )
                            sfx.play("impact_grunt_heavy" if self.move_name != "SNAPMARE" else "impact_grunt", x=imp_x)
                            if self.move_name == "SUPERPLEX":
                                sfx.play("crowd_ooh")
                                sfx.play_crowd_pop(1.0)
                                if getattr(manager, "atmosphere", None) is not None:
                                    manager.atmosphere.add_heat(28.0, force_chant="HOLY COW!!")
                                manager.queue_replay("TOP-ROPE SUPERPLEX!!")
                                if manager.telemetry is not None:
                                    manager.telemetry.record_moment(f"TOP-ROPE SUPERPLEX BY {w.name}!!", 92)
                            elif self.move_name == "HART ATTACK":
                                sfx.play("crowd_ooh")
                                sfx.play_crowd_pop(1.0)
                                if getattr(manager, "atmosphere", None) is not None:
                                    manager.atmosphere.add_heat(26.0, force_chant="HOLY COW!!")
                                manager.queue_replay("TAG TEAM FINISHER!!")
                                if manager.telemetry is not None:
                                    manager.telemetry.record_moment(f"TAG TEAM FINISHER: {w.name} HITS THE HART ATTACK!!", 94)
                            elif self.move_name == "DOUBLE CLOTHESLINE":
                                sfx.play("punch_3", x=imp_x)
                                sfx.play_crowd_pop(0.85)
                            elif self.move_name == "HAIR-PULL MAT SLAM":
                                sfx.play("crowd_boo")
                                if getattr(manager, "atmosphere", None) is not None:
                                    manager.atmosphere.add_heat(8.0)
                            elif self.move_name == "LOW BLOW":
                                sfx.play("crowd_boo")
                            elif self.move_name == "FROG SPLASH":
                                sfx.play("crowd_ooh")
                                sfx.play_crowd_pop(0.90)
                            elif self.move_name == "FLYING CROSSBODY":
                                sfx.play_crowd_pop(0.65)
                            elif self.move_name == "STINGER SPLASH":
                                sfx.play("corner_crash", x=imp_x)
                                sfx.play("crowd_ooh")
                                if not v.outside_ring and hasattr(ring, "trigger_rope_bounce"):
                                    ring.trigger_rope_bounce("left" if imp_x < 640.0 else "right", 28.0)
                                    ring.trigger_rope_bounce("top" if imp_y < 360.0 else "bottom", 24.0)
                            if is_signature_finisher:
                                if getattr(w, "alignment", "face") == "heel":
                                    sfx.play("crowd_boo")
                                    sfx.play_crowd_pop(0.75)
                                else:
                                    sfx.play_crowd_pop(1.0)
                                if manager.telemetry is not None:
                                    manager.telemetry.finishers_hit += 1
                                    manager.telemetry.record_moment(f"SIGNATURE FINISHER: {w.name}'S {self.move_name}!!", 86)
                                if getattr(manager, "commentary", None) is not None:
                                    manager.commentary.trigger(
                                        "finisher", a=w.name, b=v.name, move=self.move_name, priority=90, crowd_fx=crowd_fx,
                                        a_align=getattr(w, "alignment", "face"), b_align=getattr(v, "alignment", "face"),
                                        a_id=getattr(w, "roster_id", ""), b_id=getattr(v, "roster_id", ""),
                                    )
                                if getattr(manager, "atmosphere", None) is not None:
                                    manager.atmosphere.add_heat(22.0)
                                manager.queue_replay(mdef.get("replay_label", f"FINISHER: {self.move_name}!!"))
                            elif is_critical_finisher:
                                sfx.play_crowd_pop(0.95)
                                if manager.telemetry is not None:
                                    manager.telemetry.critical_finishers_hit += 1
                                    manager.telemetry.finishers_hit += 1
                                    manager.telemetry.record_moment(f"CRITICAL FINISHER: {w.name}'S {self.move_name}!!", 90)
                                if getattr(manager, "commentary", None) is not None:
                                    manager.commentary.trigger("critical_finisher", a=w.name, b=v.name, move=self.move_name, priority=92, crowd_fx=crowd_fx)
                                if getattr(manager, "atmosphere", None) is not None:
                                    manager.atmosphere.add_heat(24.0)
                                manager.queue_replay(mdef.get("replay_label", f"CRITICAL {self.move_name}!!"))
                            if hasattr(sfx, "play_move_callout"):
                                sfx.play_move_callout(self.move_name, sim_tick=getattr(sfx, "sim_tick", None), actor_id=w.slot)
                            if not v.outside_ring and self.move_name not in ("BACKBREAKER", "LOW BLOW"):
                                explicit_mb = mdef.get("mat_bounce")
                                mb = float(explicit_mb) if explicit_mb is not None else (
                                    155.0 if self.move_name == "SUPERPLEX" else (
                                        148.0 if self.move_name == "HART ATTACK" else (
                                            142.0 if is_critical_finisher else (
                                                135.0 if self.move_name == "FROG SPLASH" else (
                                                    132.0 if self.move_name == "POWERBOMB" else (
                                                        130.0 if self.move_name == "GERMAN SUPLEX" else (
                                                            128.0 if self.move_name == "FULL NELSON SLAM" else (
                                                                126.0 if self.move_name == "SPINEBUSTER" else (
                                                                    125.0 if self.move_name in ("BELLY-TO-BELLY SUPLEX", "STINGER SPLASH") else (
                                                                        122.0 if self.move_name in ("VERTICAL SUPLEX", "PILEDRIVER") else (
                                                                            120.0 if self.move_name == "DOUBLE CLOTHESLINE" else (
                                                                                108.0 if self.move_name in ("SWINGING NECKBREAKER", "FLYING CROSSBODY") else (
                                                                                    105.0 if self.move_name == "HIP TOSS" else (
                                                                                        102.0 if self.move_name == "RUSSIAN LEG SWEEP" else (
                                                                                            82.0 if self.move_name == "HAIR-PULL MAT SLAM" else (
                                                                                                75.0 if self.move_name == "ARM DRAG" else (
                                                                                                    55.0 if self.move_name == "SNAPMARE" else 115.0
                                                                                                )
                                                                                            )
                                                                                        )
                                                                                    )
                                                                                )
                                                                            )
                                                                        )
                                                                    )
                                                                )
                                                            )
                                                        )
                                                    )
                                                )
                                            )
                                        )
                                    )
                                )
                                ring.trigger_mat_bounce(mb)
                            imp_fx_y = (imp_y - v.z * 0.5) if self.move_name == "BACKBREAKER" else imp_y
                            fx_factory(sparks, waves, dusts, imp_x, imp_fx_y, heavy=(self.move_name != "SNAPMARE"))
                            callout_col = (255, 118, 92) if (is_signature_finisher or is_critical_finisher or self.move_name in ("SUPERPLEX", "HART ATTACK")) else (255, 232, 92)
                            disp_mv = (
                                get_corner_splash_branch(w)
                                if self.move_name == "STINGER SPLASH"
                                else (
                                    "DOUBLE TEAM" if self.move_name == "DOUBLE CLOTHESLINE" else (
                                        "TOP-ROPE SUPERPLEX" if self.move_name == "SUPERPLEX" else self.move_name
                                    )
                                )
                            )
                            callouts.append(FloatingCallout(disp_mv + ("!!" if (is_signature_finisher or is_critical_finisher or self.move_name in ("SUPERPLEX", "STINGER SPLASH", "FROG SPLASH", "DOUBLE CLOTHESLINE", "HART ATTACK")) else "!"), imp_x, imp_y - 96.0, callout_col))
                            sh_ret_t, sh_ret_m = (
                                (0.26, 13.0) if (is_signature_finisher or is_critical_finisher) else (
                                    (0.22, 11.5) if self.move_name in ("POWERBOMB", "SPINEBUSTER") else (
                                        (0.11, 5.5) if self.move_name == "SNAPMARE" else (
                                            (0.15, 8.0) if self.move_name == "ARM DRAG" else (0.20, 10.5)
                                        )
                                    )
                                )
                            )

                    # Optional Multi-Impact Strike Ticks (Lou Thesz Press t=18/28/38, Corner 10-Punch t=18..58, Stunner gut kick t=8!)
                    if tick_spec.multi_impact_ticks:
                        total_mi = len(tick_spec.multi_impact_ticks)
                        is_c10 = (self.move_name == "CORNER 10-PUNCH")
                        is_fin_mi = (MOVE_DEFS.get(self.move_name, {}).get("tier") == "finisher")
                        for m_idx, (imp_t, m_dmg, m_sfx, m_zone) in enumerate(tick_spec.multi_impact_ticks):
                            if cur_tick >= imp_t and m_idx not in self.fired_multi_impacts:
                                self.fired_multi_impacts.add(m_idx)
                                mi_scale = (0.50 * getattr(w, "speed_mult", 1.0) + 0.50 * w.power_mult) if is_c10 else w.power_mult
                                eff_m = float(m_dmg) * mi_scale * getattr(v, "damage_taken_mult", 1.0)
                                v.damage = min(100.0, v.damage + v.sim_dmg_scale * (eff_m))
                                v.since_hit_timer = 0.0
                                v.hit_flash = 0.12
                                if hasattr(v, "apply_limb_wear"):
                                    v.apply_limb_wear(m_zone, 1.8 if is_c10 else (1.5 if is_fin_mi else 2.85))
                                if not is_fin_mi:
                                    w.add_momentum(3.2 if is_c10 else 3.0)
                                sfx.play(m_sfx, x=v.x)
                                sfx.play("impact_grunt", x=v.x)
                                is_last_mi = (m_idx == total_mi - 1)
                                fx_factory(sparks, waves, dusts, v.x, v.y - (78.0 if is_c10 else (46.0 if is_fin_mi else 34.0)), heavy=(is_last_mi and not is_fin_mi))
                                sh_ret_t = max(sh_ret_t, 0.12 if (is_last_mi and not is_fin_mi) else 0.07)
                                sh_ret_m = max(sh_ret_m, 7.0 if (is_last_mi and not is_fin_mi) else 4.0)
                                if is_c10:
                                    pop_s = min(0.90, 0.40 + 0.125 * m_idx)
                                    sfx.play_crowd_pop(pop_s)
                                    callouts.append(FloatingCallout(f"{m_idx + 1}!", v.x, v.y - 122.0, (255, 228, 78)))
                                elif is_last_mi and self.move_name == "LOU THESZ PRESS":
                                    sfx.play_crowd_pop(0.70)
                                    callouts.append(FloatingCallout("GROUND & POUND!!", v.x, v.y - 116.0, (255, 224, 72)))
                                    if getattr(manager, "commentary", None) is not None and MOVE_DEFS.get(self.move_name, {}).get("comeback_callout"):
                                        manager.commentary.trigger(
                                            "comeback", a=w.name, b=v.name, move=self.move_name,
                                            priority=78, crowd_fx=crowd_fx,
                                            a_align=getattr(w, "alignment", "face"),
                                        )

                    # Optional Secondary Mat Landing (Backbreaker/Piledriver t=49 / Hip Toss t=32 / Packs 02-08 bounce: ZERO extra dmg!)
                    if (
                        tick_spec.secondary_landing_tick is not None
                        and cur_tick >= tick_spec.secondary_landing_tick
                        and not self.secondary_impact_fired
                    ):
                        self.secondary_impact_fired = True
                        if self.move_name in (
                            "HIP TOSS", "RUNNING BULLDOG",
                            "SCOOP POWERSLAM", "SIDEWALK SLAM", "SAMOAN DROP", "SNAP SUPLEX",
                            "GERMAN SUPLEX", "BELLY-TO-BELLY SUPLEX", "BACK DROP",
                            "RUSSIAN LEG SWEEP", "FULL NELSON SLAM",
                            "STINGER SPLASH", "SUPERPLEX", "FLYING CROSSBODY", "FROG SPLASH",
                            "HAIR-PULL MAT SLAM", "DOUBLE CLOTHESLINE", "HART ATTACK",
                            "CHOKESLAM", "TOMBSTONE PILEDRIVER", "STONE COLD STUNNER", "DIAMOND CUTTER",
                        ):
                            sfx.play("bounce", x=v.x, volume=0.78)
                            if not v.outside_ring:
                                explicit_sec_mb = MOVE_DEFS.get(self.move_name, {}).get("mat_bounce")
                                ring.trigger_mat_bounce(
                                    float(explicit_sec_mb) if explicit_sec_mb is not None else (
                                        155.0 if self.move_name == "SUPERPLEX" else (
                                            148.0 if self.move_name == "HART ATTACK" else (
                                                135.0 if self.move_name == "FROG SPLASH" else (
                                                    125.0 if self.move_name == "STINGER SPLASH" else (
                                                        120.0 if self.move_name == "DOUBLE CLOTHESLINE" else (
                                                            82.0 if self.move_name == "HAIR-PULL MAT SLAM" else (
                                                                64.0 if self.move_name in ("GERMAN SUPLEX", "FULL NELSON SLAM") else (
                                                                    62.0 if self.move_name in ("RUNNING BULLDOG", "SAMOAN DROP", "SCOOP POWERSLAM", "BELLY-TO-BELLY SUPLEX", "FLYING CROSSBODY") else 60.0
                                                                )
                                                            )
                                                        )
                                                    )
                                                )
                                            )
                                        )
                                    )
                                )
                        else:
                            sfx.play("mat", x=v.x, volume=0.72)
                            if not v.outside_ring:
                                ring.trigger_mat_bounce(52.0)

                    # Exact End-Tick Handoff (zero teleport; preserves final root & honors knockout/stun rules!)
                    if next_tick >= tick_spec.end_tick:
                        w.z = 0.0
                        w.vz = 0.0
                        w.start_state(tick_spec.attacker_end_state)
                        w.clamp_to_ring(ring, sfx)
                        if self.partner is not None:
                            if self.partner_apron_origin is not None:
                                px0, py0, pfac0 = self.partner_apron_origin
                                self.partner.x, self.partner.y, self.partner.facing = px0, py0, pfac0
                            self.partner.z = 0.0
                            self.partner.vz = 0.0
                            self.partner.role = "apron"
                            self.partner.is_legal = False
                            self.partner.start_state("idle")
                            if hasattr(self.partner, "snapshot_prev"):
                                self.partner.snapshot_prev()
                        if not self.defender_released:
                            v.z = 0.0
                            v.vz = 0.0
                            v.vx = 0.0
                            v.vy = 0.0
                            if tick_spec.defender_end_state in ("down", "down_prone"):
                                elapsed_down = (
                                    max(0.0, (tick_spec.end_tick - tick_spec.primary_impact_tick) / float(REFERENCE_TICK_RATE))
                                    if tick_spec.primary_impact_tick is not None
                                    else 0.0
                                )
                                base_down = max(0.65, v.compute_down_duration() - elapsed_down)
                                if v.is_sim3d:
                                    # WRC23.3: his time down starts when he is let go; taking the
                                    # follow-through off it left nearly every throw at the 0.65 s floor
                                    base_down = v.compute_down_duration()
                                if MOVE_DEFS.get(self.move_name, {}).get("short_stun", False):
                                    v.down_duration = max(0.55, base_down * 0.72)
                                elif self.move_name == "FROG SPLASH":
                                    v.down_duration = min(4.2, base_down + 0.55)
                                else:
                                    v.down_duration = base_down
                                v.start_state("down")
                                v.down_prone = (tick_spec.defender_end_state == "down_prone")
                            elif tick_spec.defender_end_state == "dizzy":
                                v.dizzy_meter = 0.0
                                v.dizzy_timer = 2.25
                                v.start_state("dizzy")
                                sfx.play("dizzy", x=v.x)
                            elif tick_spec.defender_end_state == "hit":
                                # Standing Headbutt normally staggers; apply existing dizzy/KO rules if crossed!
                                if v.damage >= 100.0 and not v.is_sim3d:      # (3D: the move leaves him standing)
                                    v.down_duration = v.compute_down_duration()
                                    v.start_state("down")
                                elif getattr(v, "dizzy_meter", 0.0) >= 90.0:
                                    v.dizzy_meter = 0.0
                                    v.dizzy_timer = 1.95
                                    v.start_state("dizzy")
                                    sfx.play("dizzy", x=v.x)
                                else:
                                    v.start_state("hit")
                                    v.hit_stun_dur = HIT_STUN_HEAVY
                            else:
                                v.start_state(tick_spec.defender_end_state)
                            v.clamp_to_ring(ring, sfx)
                        if self.move_name == "TOMBSTONE PILEDRIVER" and self.tombstone_pin_armed and not self.defender_released:
                            self.chain_pin = (w, v)
                        if (
                            manager.rules.win_ko
                            and v.damage >= 100.0
                            and MOVE_DEFS.get(self.move_name, {}).get("tier") in ("heavy", "finisher", "critical")
                            and manager.match_mode not in ("ROYAL RUMBLE", "LADDER", "TRAINING")
                        ):
                            self.match_winner = w
                            self.match_loser = v
                            self.victory_banner = f"KNOCKOUT!!  {w.name} WINS BY KO!"
                        self.done = True
                    return sh_ret_t, sh_ret_m

                self.timer += dt
                eval_name = self.move_name if self.move_name in MOVE_DEFS else "BODY SLAM"
                mdef = MOVE_DEFS[eval_name]
                p = min(1.0, self.timer / mdef["dur"])
                blend = min(1.0, self.timer / 0.09)
                self._fire_move_sfx(p, sfx)

                mf = evaluate_move_frame(eval_name, p, atk_h_scale=w.standing_h, vic_h_scale=v.standing_h)
                hit_wall = self._apply_move_state(w, v, mf, ring=ring, blend=blend)
                self._emit_vic_trail(dt, w, v, mf, trails)

                # Environmental Steel Cage Wall Slam bonus (unified episode ownership via env_collision!)
                if ring.steel_cage and hit_wall in ("left", "right", "top", "bottom") and not self.cage_wall_slammed and p >= 0.45:
                    from env_collision import record_throw_cage_impact
                    self.cage_wall_slammed = True
                    ev_cage = record_throw_cage_impact(v, hit_wall, ring, sfx, attacker=w)
                    if ev_cage is not None:
                        sfx.play("crowd_ooh")
                        fx_factory(sparks, waves, dusts, v.x, v.y, heavy=True)
                        callouts.append(FloatingCallout("CAGE WALL CRASH!!", v.x, v.y - 122.0, (118, 198, 255)))

                if p >= mdef["impact_t"] and not self.impact_fired:
                    self.impact_fired = True
                    vic_kd = mdef.get("victim_knockdown", True)
                    is_foul = mdef.get("is_foul", False)
                    manager.cam_zoom_punch = 0.06 if vic_kd else 0.03
                    imp_x, imp_y = v.x, self.anchor_y
                    if is_foul and manager.rules.dq_enabled and manager.match_mode in ("SINGLES", "TAG TEAM") and ref is not None and ref.is_watching(w.x, w.y):
                        w_cnt = ref.dq_warnings.get(id(w), 0) + 1
                        ref.dq_warnings[id(w)] = w_cnt
                        sfx.play("ref_whistle", x=ref.x)
                        sfx.play("crowd_boo")
                        if getattr(manager, "commentary", None) is not None:
                            manager.commentary.trigger(
                                "grapple_foul", a=w.name, b=v.name, move=self.move_name,
                                priority=72, crowd_fx=crowd_fx, a_align=getattr(w, "alignment", "heel"),
                            )
                        if w_cnt >= 2:
                            sfx.play_bell_finish()
                            sfx.set_mode("victory")
                            self.match_winner = v
                            self.match_loser = w
                            self.victory_banner = f"DISQUALIFICATION!!  {v.name} WINS!"
                            callouts.append(FloatingCallout("DQ!! FOUL IN FRONT OF REF!", w.x, w.y - 135.0, (255, 86, 72)))
                            self.done = True
                            return 0.14, 6.0
                        manager.flash_banner(f"FOUL!! {self.move_name}! REF WARNING ({w_cnt}/2)", 1.05)
                        callouts.append(FloatingCallout(f"REF WARNING ({w_cnt}/2)!", ref.x, ref.y - 110.0, (255, 198, 72)))
                    elif is_foul and getattr(w, "trait", "") == "dirty_heel":
                        # Dirty Heel bonus when ref is bumped/away or in No DQ!
                        w.add_momentum(6.0)
                        sfx.play("crowd_boo")
                        callouts.append(FloatingCallout("DIRTY TRICK!!", imp_x, imp_y - 122.0, (255, 138, 92)))
                        if getattr(manager, "commentary", None) is not None:
                            manager.commentary.trigger(
                                "grapple_foul", a=w.name, b=v.name, move=self.move_name,
                                priority=68, crowd_fx=crowd_fx, a_align=getattr(w, "alignment", "heel"),
                            )
                    if vic_kd and wrestlers is not None and crowd_fx is not None:
                        check_throw_domino_hits(w, v, wrestlers, manager, ring, sfx, sparks, waves, dusts, crowd_fx, callouts, fx_factory)
                    is_fin = mdef.get("tier") == "finisher"
                    # Apply throw/finisher impact damage RIGHT on impact_t (synced to sound, hit-flash & health bar!)
                    if not self.damage_applied:
                        self.damage_applied = True
                        eff_dmg = mdef["dmg"] * w.power_mult * getattr(v, "damage_taken_mult", 1.0)
                        if mdef.get("tier") == "finisher" and getattr(w, "is_sim3d", False):
                            import sim_grapple as _SGR
                            eff_dmg *= _SGR.FINISHER_DAMAGE       # WRC23.4
                        v.damage = min(100.0, v.damage + v.sim_dmg_scale * (eff_dmg))
                        if hasattr(v, "apply_limb_wear"):
                            z_mv = limb_zone_for_move(self.move_name, getattr(w, "ai_style", ""))
                            crossed = v.apply_limb_wear(z_mv, eff_dmg * 2.4)
                            if crossed and getattr(manager, "commentary", None) is not None:
                                manager.commentary.trigger(
                                    "limb_work", a=w.name, b=v.name, move=z_mv.upper(),
                                    priority=62, cooldown=6.0, crowd_fx=crowd_fx,
                                    a_align=getattr(w, "alignment", "face"),
                                )
                        v.since_hit_timer = 0.0
                        v.hit_flash = 0.16 if is_fin else 0.14
                        v.add_momentum(-6.0 if is_fin else -4.0)
                        if is_fin:
                            f_z = finisher_limb_zone(self.move_name)
                            lw_f = v.limb_wear_for(f_z) if hasattr(v, "limb_wear_for") else 0.0
                            v.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_f)
                        w.add_momentum(0.0 if is_fin else (5.0 if mdef.get("tier") == "heavy" else 4.0))
                        if not is_fin and not is_foul and getattr(manager, "commentary", None) is not None:
                            manager.commentary.trigger_throw(
                                self.move_name, a=w.name, b=v.name,
                                a_align=getattr(w, "alignment", "face"), crowd_fx=crowd_fx,
                            )
                    if vic_kd and v.outside_ring and ring.try_break_table(imp_x, imp_y):
                        sfx.play("table_break", x=imp_x)
                        sfx.play("crowd_ooh")
                        sfx.play_crowd_pop(1.0)
                        v.damage = min(100.0, v.damage + v.sim_dmg_scale * (8.5))
                        v.since_hit_timer = 0.0
                        manager.flash_banner("THROUGH THE ANNOUNCE TABLE!!", 1.45)
                        if manager.telemetry is not None:
                            manager.telemetry.table_breaks += 1
                            manager.telemetry.record_moment(f"{w.name} SMASHES {v.name} THROUGH THE ANNOUNCE TABLE!!", 96)
                        manager.queue_replay(f"{self.move_name} THROUGH THE TABLE!!")
                        fx_factory(sparks, waves, dusts, imp_x, imp_y, heavy=True)
                        return 0.30, 15.0
                    if not vic_kd:
                        if self.move_name == "ATOMIC DROP":
                            sfx.play("kick", x=imp_x)
                        elif self.move_name == "CHOKEHOLD":
                            sfx.play("grab", x=imp_x)
                        else:
                            sfx.play("punch_3", x=imp_x)
                        sfx.play("impact_grunt", x=imp_x)
                        fx_factory(sparks, waves, dusts, imp_x, imp_y, heavy=False)
                        callouts.append(FloatingCallout(self.move_name + "!", imp_x, imp_y - 96.0, (255, 224, 96)))
                        return 0.12, 6.0
                    _set_impact_weight(sfx, v)              # WRC10.2
                    if mdef.get("kind") == "superkick":
                        sfx.play("superkick", x=imp_x)
                    elif is_fin:
                        sfx.play("slam_finisher", x=imp_x)
                    elif mdef.get("tier") == "heavy":
                        sfx.play("slam_heavy", x=imp_x)
                    else:
                        sfx.play("slam", x=imp_x)
                    sfx.play("impact_grunt_heavy", x=imp_x)
                    if hasattr(sfx, "play_move_callout"):
                        sfx.play_move_callout(self.move_name, sim_tick=getattr(sfx, "sim_tick", None), actor_id=w.slot)
                    if not v.outside_ring:
                        ring.trigger_mat_bounce(145.0 if is_fin else 115.0)
                    if is_fin:
                        if getattr(w, "alignment", "face") == "heel":
                            sfx.play("crowd_boo")
                            sfx.play_crowd_pop(0.75)
                        else:
                            sfx.play_crowd_pop(1.0)
                        if manager.telemetry is not None:
                            manager.telemetry.finishers_hit += 1
                            manager.telemetry.record_moment(f"SIGNATURE FINISHER: {w.name}'S {self.move_name}!!", 86)
                        if getattr(manager, "commentary", None) is not None:
                            manager.commentary.trigger(
                                "finisher", a=w.name, b=v.name, move=self.move_name, priority=90, crowd_fx=crowd_fx,
                                a_align=getattr(w, "alignment", "face"), b_align=getattr(v, "alignment", "face"),
                                a_id=getattr(w, "roster_id", ""), b_id=getattr(v, "roster_id", ""),
                            )
                        if getattr(manager, "atmosphere", None) is not None:
                            manager.atmosphere.add_heat(22.0)
                        manager.queue_replay(f"FINISHER: {self.move_name}!!")
                    fx_factory(sparks, waves, dusts, imp_x, imp_y, heavy=True)
                    callouts.append(FloatingCallout(self.move_name + "!", imp_x, imp_y - 96.0, (255, 232, 92)))
                    return 0.22, 11.5

                if p >= 1.0:
                    is_fin = mdef.get("tier") == "finisher"
                    vic_kd = mdef.get("victim_knockdown", True)
                    if not self.damage_applied:
                        self.damage_applied = True
                        eff_dmg = mdef["dmg"] * w.power_mult * getattr(v, "damage_taken_mult", 1.0)
                        if mdef.get("tier") == "finisher" and getattr(w, "is_sim3d", False):
                            import sim_grapple as _SGR
                            eff_dmg *= _SGR.FINISHER_DAMAGE       # WRC23.4
                        v.damage = min(100.0, v.damage + v.sim_dmg_scale * (eff_dmg))
                        if hasattr(v, "apply_limb_wear"):
                            z_mv = limb_zone_for_move(self.move_name, getattr(w, "ai_style", ""))
                            v.apply_limb_wear(z_mv, eff_dmg * 2.4)
                        v.since_hit_timer = 0.0
                        v.add_momentum(-6.0 if is_fin else -4.0)
                        if is_fin:
                            f_z = finisher_limb_zone(self.move_name)
                            lw_f = v.limb_wear_for(f_z) if hasattr(v, "limb_wear_for") else 0.0
                            v.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_f)
                        w.add_momentum(0.0 if is_fin else (5.0 if mdef.get("tier") == "heavy" else 4.0))
                        if not is_fin and not is_foul and getattr(manager, "commentary", None) is not None:
                            manager.commentary.trigger_throw(
                                self.move_name, a=w.name, b=v.name,
                                a_align=getattr(w, "alignment", "face"), crowd_fx=crowd_fx,
                            )
                    # Keep exact height-scaled clamped landing coordinates from final keyframe (0.0px exit snap!)
                    mf_end = evaluate_move_frame(self.move_name, 1.0, atk_h_scale=w.standing_h, vic_h_scale=v.standing_h)
                    self._apply_move_state(w, v, mf_end, ring=ring, blend=1.0)
                    w.z = 0.0
                    v.z = 0.0
                    w.start_state("getup" if mdef["attacker_falls"] else "idle")
                    if vic_kd:
                        v.down_duration = v.compute_down_duration()
                        v.start_state("down")
                        b_vz, s_vx = THROW_BOUNCE_LAUNCH.get(self.move_name, DEFAULT_THROW_BOUNCE)
                        end_dx = float(mdef.get("end_vic_dx", 50.0))
                        launch_sign = (1.0 if end_dx >= 0.0 else -1.0) * fdir
                        v.vz = b_vz
                        v.vx = launch_sign * s_vx
                        v.vy = 0.0
                        v.mat_squash_timer = 0.12
                    else:
                        end_st = mdef.get("victim_end_state", "hit")
                        if end_st == "dizzy":
                            v.dizzy_timer = 1.95
                            v.start_state("dizzy")
                            sfx.play("dizzy", x=v.x)
                        else:
                            v.gut_hit = (self.move_name == "EYE RAKE")
                            v.start_state("hit")
                            v.hit_stun_dur = HIT_STUN_HEAVY
                    w.clamp_to_ring(ring, sfx)
                    v.clamp_to_ring(ring, sfx)
                    v.hit_flash = 0.12
                    if (
                        manager.rules.win_ko
                        and v.damage >= 100.0
                        and mdef.get("tier") in ("heavy", "finisher", "critical")
                        and manager.match_mode not in ("ROYAL RUMBLE", "LADDER", "TRAINING")
                    ):
                        self.match_winner = w
                        self.match_loser = v
                        self.victory_banner = f"KNOCKOUT!!  {w.name} WINS BY KO!"
                    self.done = True
                return 0.0, 0.0

        return 0.0, 0.0

    def draw_ui(self, surf: pygame.Surface, font: pygame.font.Font, big_font: pygame.font.Font, multi_man: bool = False, camera=None, grapple_loadout_mode: str = "CLASSIC") -> None:
        if self.done:
            return
        if self.kind == "grapple" and self.p1 is not None and self.p2 is not None:
            if multi_man and not (self.is_human(self.p1) or self.is_human(self.p2)):
                return
            sx, sy = camera.world_to_screen(self.anchor_x, self.anchor_y - 216.0) if camera is not None else (self.anchor_x, self.anchor_y - 216.0)
            cx = max(200, min(WINDOW_W - 200, int(sx)))
            top_y = max(92, int(sy))

            if self.phase in ("approach", "mash"):
                # Iconic 1993 WWF Royal Rumble Brushed-Steel Tug-of-War Capsule Meter!
                if multi_man:
                    # Compact top-left tucked cleanly right underneath P1's broadcast card & finisher ribbon
                    bw, bh = 188, 28
                    bx, by = 18, 84
                else:
                    # Centered directly beneath the Top-Center PPV Match Bug (zero overlap with clock/stakes!)
                    bw, bh = 216, 26
                    bx, by = WINDOW_W // 2 - bw // 2, 60

                # Modern angled tug-of-war meter: black frame, dark well, red accent base
                sk = 10
                pygame.draw.polygon(surf, (0, 0, 0), slant_points(pygame.Rect(bx - 4, by - 4, bw + 8, bh + 8), sk))
                pygame.draw.polygon(surf, (24, 24, 30), slant_points(pygame.Rect(bx, by, bw, bh), sk))
                pygame.draw.polygon(surf, THEME["accent"], slant_points(pygame.Rect(bx - 2, by + bh + 1, bw + 2, 3), 2))
                inner_x, inner_y, inner_w, inner_h = bx + 6, by + 3, bw - 12, bh - 6
                pygame.draw.rect(surf, (40, 40, 48), (inner_x, inner_y, inner_w, max(2, inner_h // 3)))

                if self.grapple_mode == "TIMING":
                    gx0 = inner_x + int(inner_w * 0.38)
                    pygame.draw.rect(surf, THEME["live"], (gx0, inner_y + 1, int(inner_w * 0.24), inner_h - 2))
                    gold0 = inner_x + int(inner_w * 0.46)
                    pygame.draw.rect(surf, THEME["gold"], (gold0, inner_y + 1, int(inner_w * 0.08), inner_h - 2))
                    nx = inner_x + int(inner_w * self.timing_cursor)
                    pygame.draw.rect(surf, (0, 0, 0), (nx - 4, by - 4, 8, bh + 8))
                    pygame.draw.rect(surf, (255, 255, 255), (nx - 2, by - 3, 4, bh + 6))
                else:
                    # Subtle team-colored advantage tint inside leading half (keeps authentic metallic capsule look!)
                    mid_x = inner_x + inner_w // 2
                    vis_m = max(-1.0, min(1.0, self.needle_vis))
                    nx = inner_x + int(inner_w * (0.5 + 0.5 * vis_m))
                    if abs(vis_m) > 0.06:
                        fill_x0 = min(mid_x, nx)
                        fill_w = max(2, abs(nx - mid_x))
                        lead_col = (242, 198, 56) if abs(self.meter) >= 0.84 else ((76, 212, 124) if abs(self.meter) >= 0.66 else ((88, 186, 244) if abs(self.meter) >= 0.46 else (136, 142, 156)))
                        tint = pygame.Surface((fill_w, inner_h - 2), pygame.SRCALPHA)
                        tint.fill((*lead_col, 138))
                        surf.blit(tint, (fill_x0, inner_y + 1))

                    # 8 Crisp Vertical Capsule Tick Grooves (4 left, 4 right matching live threshold notches!)
                    for frac in (-0.84, -0.66, -0.46, -0.24, 0.24, 0.46, 0.66, 0.84):
                        tx = inner_x + int(inner_w * (0.5 + 0.5 * frac))
                        pygame.draw.line(surf, (70, 72, 84), (tx, inner_y + inner_h - 6), (tx, inner_y + inner_h - 1), 1)
                    # Center divider
                    pygame.draw.line(surf, (150, 152, 164), (mid_x, inner_y), (mid_x, inner_y + inner_h - 1), 1)

                    # Needle: white blade with red core
                    nx = max(inner_x + 4, min(inner_x + inner_w - 4, nx))
                    pygame.draw.rect(surf, (0, 0, 0), (nx - 5, by - 4, 10, bh + 8))
                    pygame.draw.rect(surf, (255, 255, 255), (nx - 3, by - 3, 6, bh + 6))
                    pygame.draw.rect(surf, THEME["accent"], (nx - 1, by - 1, 2, bh + 2))

                # Compact non-intrusive status tag directly below capsule (zero giant text walls!)
                lead_p1 = self.meter
                if self.grapple_mode == "TIMING":
                    tag_s, tag_c = "TIMING: HIT AT CENTER!", (255, 232, 86)
                elif self.grapple_stance == "rear":
                    opp_dmg_r = self.p2.damage if self.p2 is not None else 0.0
                    r_e1 = ROSTER_BY_ID.get(self.p1.roster_id) if self.p1 is not None else None
                    ra = resolve_grapple_move("A", target_damage=opp_dmg_r, roster_entry=r_e1, stance="rear")
                    rb = resolve_grapple_move("B", target_damage=opp_dmg_r, roster_entry=r_e1, stance="rear")
                    rx = resolve_grapple_move("X", target_damage=opp_dmg_r, roster_entry=r_e1, stance="rear")
                    tag_s = f"WAISTLOCK! A:{ra[:9]} B:{rb[:9]} X:{rx[:9]}"
                    tag_c = (255, 224, 72)
                elif lead_p1 >= 0.62:
                    opp_dmg = self.p2.damage if self.p2 is not None else 0.0
                    t_cfg = get_damage_tier_config()
                    use_sig_hud = (grapple_loadout_mode == "SIGNATURE")
                    if use_sig_hud and self.p1 is not None:
                        r_e1 = ROSTER_BY_ID.get(self.p1.roster_id)
                        fa = resolve_grapple_move("A", target_damage=opp_dmg, roster_entry=r_e1, stance="front", use_signature_loadout=True)
                        fb = resolve_grapple_move("B", target_damage=opp_dmg, roster_entry=r_e1, stance="front", use_signature_loadout=True)
                        fx = resolve_grapple_move("X", target_damage=opp_dmg, roster_entry=r_e1, stance="front", use_signature_loadout=True)
                        is_crit_h = t_cfg.critical_tier_active and opp_dmg >= t_cfg.critical_threshold
                        is_hi_h = t_cfg.high_tier_active and opp_dmg >= t_cfg.high_threshold
                        pref = "CRITICAL!" if is_crit_h else ("HIGH READY!" if is_hi_h else "MOVE READY!")
                        tag_s = f"{pref} A:{fa[:9]} B:{fb[:9]} X:{fx[:9]}"
                        tag_c = (255, 86, 86) if is_crit_h else ((255, 138, 92) if is_hi_h else ((255, 224, 92) if opp_dmg >= t_cfg.medium_threshold else (118, 246, 162)))
                    elif t_cfg.critical_tier_active and opp_dmg >= t_cfg.critical_threshold:
                        tag_s = "CRITICAL! A:RAZOR'S EDGE B:SPEAR X:F5"
                        tag_c = (255, 86, 86)
                    elif t_cfg.high_tier_active and opp_dmg >= t_cfg.high_threshold:
                        tag_s = "HIGH READY! A:PWRBOMB B:SPINEBST X:NECKBRKR"
                        tag_c = (255, 138, 92)
                    elif opp_dmg >= t_cfg.medium_threshold:
                        tag_s = "MOVE READY! A:SUPLEX B:PILEDRVR X:HEADBUTT"
                        tag_c = (255, 224, 92)
                    else:
                        tag_s = "MOVE READY! A:SLAM B:BACKBRKR X:DDT"
                        tag_c = (118, 246, 162)
                elif lead_p1 >= 0.46:
                    tag_s, tag_c = "WHIP READY! Y:IRISH WHIP • KEEP MASHING", (132, 218, 255)
                elif lead_p1 <= -0.30:
                    tag_s, tag_c = "SHIFT/LT: SHOVE FREE!", (255, 118, 92)
                else:
                    tag_s, tag_c = "MASH! • STEER • SHIFT:KNEE/BREAK", (236, 240, 248)
                plate = build_text_plate(tag_s, font, tag_c, tag_c, height=20, pad_x=10)
                lx = (bx + bw // 2 - plate.get_width() // 2) if not multi_man else bx
                surf.blit(plate, (lx, by + bh + 7))

            elif self.phase == "choose" and self.winner is not None:
                if multi_man and not self.is_human(self.winner):
                    return
                by = max(92, top_y - 8)
                headline_plate(surf, f"{self.winner.name} IN CONTROL", cx, by - 40, 22, self.winner.color)
                tgt_dmg = self.loser.damage if self.loser is not None else 0.0
                r_ent = ROSTER_BY_ID.get(self.winner.roster_id)
                use_sig = (grapple_loadout_mode == "SIGNATURE")
                mv_a = resolve_grapple_move("A", wrestler_id=self.winner.roster_id, target_damage=tgt_dmg, roster_entry=r_ent, stance=self.grapple_stance, use_signature_loadout=use_sig)
                mv_b = resolve_grapple_move("B", wrestler_id=self.winner.roster_id, target_damage=tgt_dmg, roster_entry=r_ent, stance=self.grapple_stance, use_signature_loadout=use_sig)
                mv_x = resolve_grapple_move("X", wrestler_id=self.winner.roster_id, target_damage=tgt_dmg, roster_entry=r_ent, stance=self.grapple_stance, use_signature_loadout=use_sig)
                mv_y = resolve_grapple_move("Y", wrestler_id=self.winner.roster_id, target_damage=tgt_dmg, roster_entry=r_ent, stance=self.grapple_stance, use_signature_loadout=use_sig)
                prompt = f"A: {mv_a}   •   B: {mv_b}   •   X: {mv_x}   •   Y: {mv_y}"
                plate = build_text_plate(prompt, font, (246, 246, 250), self.winner.color, height=26, pad_x=12)
                px = max(12, min(WINDOW_W - plate.get_width() - 12, cx - plate.get_width() // 2))
                surf.blit(plate, (px, by))

        elif self.kind in ("pin", "submission"):
            sx, sy = camera.world_to_screen(self.anchor_x, self.anchor_y - 166.0) if camera is not None else (self.anchor_x, self.anchor_y - 166.0)
            cx = max(180, min(WINDOW_W - 180, int(sx)))
            by = max(98, int(sy))
            if self.kind == "submission":
                title = f"TIMED ESCAPE ({self.sub_hits}/{self.sub_hits_needed}) — PRESS A / SPACE IN GREEN!"
            else:
                title = "TIMED KICK-OUT! — PRESS A / SPACE IN GREEN!"
            tpill = text_plate(surf, title, font, cx, by - 30, (255, 255, 255), tag="SUB" if self.kind == "submission" else "PIN", height=22)

            if self.dirty_pin:
                text_plate(surf, f"DIRTY PIN! ({self.dirty_pin_label})", font, cx, tpill.top - 24, (255, 150, 120), THEME["danger"], height=20)
            elif self.victim is not None and self.victim.finisher_stun_timer > 0.0:
                text_plate(surf, "FINISHER STUN!", font, cx, tpill.top - 24, (255, 150, 120), THEME["danger"], height=20)

            bw, bh = 248, 22
            bx = cx - bw // 2
            border_col = THEME["danger"] if self.pin_lockout > 0.0 else (0, 0, 0)
            pygame.draw.rect(surf, border_col, (bx - 3, by - 3, bw + 6, bh + 6))
            pygame.draw.rect(surf, (28, 28, 34), (bx, by, bw, bh))
            pygame.draw.rect(surf, THEME["accent"], (bx - 3, by + bh + 3, bw + 6, 3))

            gx0 = bx + int(bw * self.pin_zone_lo)
            gw = max(6, int(bw * (self.pin_zone_hi - self.pin_zone_lo)))
            pygame.draw.rect(surf, THEME["live"], (gx0, by + 1, gw, bh - 2))
            gold_x0 = bx + int(bw * self.pin_gold_lo)
            gold_w = max(4, int(bw * (self.pin_gold_hi - self.pin_gold_lo)))
            pygame.draw.rect(surf, THEME["gold"], (gold_x0, by + 1, gold_w, bh - 2))

            nx = bx + int(bw * self.pin_cursor)
            needle_col = THEME["danger"] if self.pin_lockout > 0.0 else (255, 255, 255)
            pygame.draw.rect(surf, (0, 0, 0), (nx - 4, by - 6, 8, bh + 12))
            pygame.draw.rect(surf, needle_col, (nx - 2, by - 5, 4, bh + 10))


class MatchManager:
    """Multi-Wrestler Match Controller managing N simultaneous Interactions, break-ups & match rules."""

    def __init__(self, paired_anims: dict, rng: random.Random | None = None, telemetry=None) -> None:
        self.paired_anims = paired_anims
        self.rng: random.Random = rng if rng is not None else random.Random(42)
        self.telemetry = telemetry
        self.grapple_mode = "MASH"
        self.grapple_loadout_mode = "CLASSIC"
        self.match_mode = "SINGLES"
        self.ai_difficulty = "NORMAL"
        self.rules = MatchRules()
        self.commentary = None
        self.atmosphere = None
        self.reset()

    def reset(self) -> None:
        self.mode = "none"  # "none" (live) or "victory"
        self.interactions: list[Interaction] = []
        self.winner = None
        self.loser = None
        self.cam_zoom_punch = 0.0
        self.banner_text = ""
        self.banner_timer = 0.0
        self.ringout_timer = 0.0
        self.ringout_count = 0
        self.ringout_limit = 10
        self.falls_score: dict[int, int] = {}
        self.falls_history: list[dict] = []
        self.iron_man_overtime: bool = False
        self.replay_trigger_queue: list[str] = []

    def queue_replay(self, label: str) -> None:
        if label:
            self.replay_trigger_queue.append(str(label))

    def pop_replay_trigger(self) -> str:
        return self.replay_trigger_queue.pop(0) if self.replay_trigger_queue else ""

    @property
    def is_victory(self) -> bool:
        return self.mode == "victory"

    def is_busy(self, w) -> bool:
        return self.mode == "victory" or any(it.involves(w) and not it.done for it in self.interactions)

    def interaction_for(self, w) -> Interaction | None:
        for it in self.interactions:
            if not it.done and it.involves(w):
                return it
        return None

    def active_pin_or_sub(self) -> Interaction | None:
        for it in self.interactions:
            if not it.done and it.kind in ("pin", "submission"):
                return it
        return None

    def flash_banner(self, text: str, dur: float = 0.95) -> None:
        self.banner_text = text
        self.banner_timer = dur

    def try_breakup(self, breaker, target, sfx, callouts: list[FloatingCallout]) -> bool:
        it = self.interaction_for(target)
        if it is None or it.involves(breaker):
            return False
        if (
            it.kind in ("pin", "submission", "pullup")
            or (it.kind == "grapple" and it.phase in ("approach", "mash", "choose", "tie"))
            or (it.kind == "grapple" and it.phase == "throw" and not it.impact_fired)
        ):
            it.interrupt(breaker, sfx, callouts, self)
            return True
        return False

    def try_counter_running(self, defender, runner, sfx) -> bool:
        if self.is_busy(defender) or self.is_busy(runner) or defender.outside_ring != runner.outside_ring:
            return False
        if getattr(defender, "ring_zone", "ring") != getattr(runner, "ring_zone", "ring"):
            return False
        if not defender.can_act() or runner.state not in ("rope_run", "rope_rebound", "run"):
            return False
        if not in_reach(defender, runner, 136.0, 40.0):
            return False
        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = defender
        it.loser = runner
        it.p1 = defender
        it.p2 = runner
        it.is_running_counter = True
        defender.facing = "R" if runner.x >= defender.x else "L"
        if can_trigger_cutter_outta_nowhere(defender, runner):
            defender.momentum = 0.0
            sfx.play("finisher")
            it.start_throw("DIAMOND CUTTER", sfx, self, allow_reverse=False)
            self.interactions.append(it)
            self.flash_banner("DIAMOND CUTTER OUTTA NOWHERE!!", 1.35)
            sfx.play_crowd_pop(1.0)
            return True
        def_wc = getattr(defender, "weight_class", "heavy")
        run_wc = getattr(runner, "weight_class", "heavy")
        def_spd = getattr(defender, "speed_mult", 1.0)
        def_pwr = getattr(defender, "power_mult", 1.0)
        def_style = getattr(defender, "ai_style", "")
        can_ad = can_use_arm_drag(def_wc, def_spd)
        can_ht = can_hip_toss_target(def_wc, run_wc, def_pwr)
        can_tp = can_use_lou_thesz_press(def_style, def_wc)
        can_ps = can_counter_runner_with_powerslam(def_style, def_wc) and can_execute_pack03_lift(def_wc, run_wc, "SCOOP POWERSLAM")[0]
        can_b2b = can_counter_runner_with_belly_to_belly(getattr(defender, "roster_id", ""))
        is_comeback = (getattr(defender, "damage", 0.0) >= 55.0 and getattr(defender, "momentum", 0.0) >= 55.0)
        roll = self.rng.random()
        if can_tp and is_comeback and roll < 0.45:
            counter_mv = "LOU THESZ PRESS"
        elif can_ps and can_b2b and roll < 0.62:
            counter_mv = "SCOOP POWERSLAM" if roll < 0.34 else "BELLY-TO-BELLY SUPLEX"
        elif can_ps and roll < 0.40:
            counter_mv = "SCOOP POWERSLAM"
        elif can_b2b and roll < 0.35:
            counter_mv = "BELLY-TO-BELLY SUPLEX"
        elif can_ad:
            if roll < 0.44:
                counter_mv = "ARM DRAG"
            elif can_ht and roll < 0.74:
                counter_mv = "HIP TOSS"
            else:
                counter_mv = "BACK DROP"
        else:
            counter_mv = "HIP TOSS" if (can_ht and roll < 0.45) else "BACK DROP"
        pick = getattr(self, "whip_pick", None)             # WRC26.2: the 3D game's own catch for a whipped man
        if pick is not None and getattr(runner, "whipped_run", False):
            counter_mv = pick(defender, runner, counter_mv, self.rng)
        it.start_throw(counter_mv, sfx, self)
        self.interactions.append(it)
        self.flash_banner(f"COUNTER {counter_mv}!", 0.95)
        sfx.play_crowd_pop(0.65)
        return True

    def try_running_catch_grapple(self, runner, target, sfx) -> bool:
        """Pack 02 Running X Attack Grapple: triggers Lou Thesz Press (brawler/allrounder) or Running Bulldog!"""
        if self.is_busy(runner) or self.is_busy(target) or runner.outside_ring != target.outside_ring:
            return False
        if getattr(runner, "ring_zone", "ring") != getattr(target, "ring_zone", "ring"):
            return False
        if runner.state not in ("rope_run", "rope_rebound") or not target.is_standing():
            return False
        if not in_reach(runner, target, 136.0, 44.0):
            return False
        r_wc = getattr(runner, "weight_class", "heavy")
        r_style = getattr(runner, "ai_style", "")
        can_tp = can_use_lou_thesz_press(r_style, r_wc)
        can_bd = can_use_running_bulldog(r_wc)
        if not can_tp and not can_bd:
            return False
        is_comeback = (getattr(runner, "damage", 0.0) >= 55.0 and getattr(runner, "momentum", 0.0) >= 55.0)
        if can_tp and (is_comeback or not can_bd or self.rng.random() < 0.55):
            mv = "LOU THESZ PRESS"
        else:
            mv = "RUNNING BULLDOG"
        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = runner
        it.loser = target
        it.p1 = runner
        it.p2 = target
        runner.facing = "R" if target.x >= runner.x else "L"
        it.start_throw(mv, sfx, self, allow_reverse=False)
        self.interactions.append(it)
        self.flash_banner(f"{mv}!!", 1.05)
        sfx.play_crowd_pop(0.55)
        return True

    def try_midair_catch(self, defender, diver, sfx, callouts: list[FloatingCallout] | None = None) -> bool:
        """Genesis WWF Royal Rumble (0x00536E) Mid-Air Dive Catch -> Instant Body Slam counter!"""
        if self.is_busy(defender) or self.is_busy(diver) or defender.outside_ring != diver.outside_ring:
            return False
        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = defender
        it.loser = diver
        it.p1 = defender
        it.p2 = diver
        defender.facing = "R" if diver.x >= defender.x else "L"
        diver.z = 26.0
        diver.vz = 0.0
        if can_trigger_cutter_outta_nowhere(defender, diver):
            defender.momentum = 0.0
            sfx.play("finisher")
            it.start_throw("DIAMOND CUTTER", sfx, self, callouts=callouts, allow_reverse=False)
            self.interactions.append(it)
            self.flash_banner("DIAMOND CUTTER OUTTA NOWHERE!!", 1.35)
            if callouts is not None:
                callouts.append(FloatingCallout("OUTTA NOWHERE!!", defender.x, defender.y - 135.0, (255, 224, 92)))
            sfx.play_crowd_pop(1.0)
            return True
        move_c = "BODY SLAM"
        it.start_throw(move_c, sfx, self, callouts=callouts, allow_reverse=False)
        self.interactions.append(it)
        self.flash_banner(f"CAUGHT IN MID-AIR!!  {move_c}!!", 1.15)
        if callouts is not None:
            callouts.append(FloatingCallout("CAUGHT IN MID-AIR!!", defender.x, defender.y - 135.0, (112, 244, 196)))
        sfx.play("parry", x=defender.x)
        sfx.play("crowd_ooh")
        sfx.play_crowd_pop(0.85)
        return True

    def _record_submission_finisher_hooks(self, attacker, victim, sfx) -> None:
        """Credit telemetry, commentary, crowd heat, WrestleFest move callout & replay for submission finishers."""
        if self.telemetry is not None:
            self.telemetry.finishers_hit += 1
            self.telemetry.record_move(attacker.finisher_name)
            self.telemetry.record_moment(f"SUBMISSION FINISHER: {attacker.name} LOCKS IN {attacker.finisher_name}!!", 86)
        if getattr(self, "commentary", None) is not None:
            self.commentary.trigger(
                "finisher", a=attacker.name, b=victim.name, move=attacker.finisher_name, priority=90,
                a_align=getattr(attacker, "alignment", "face"), b_align=getattr(victim, "alignment", "face"),
                a_id=getattr(attacker, "roster_id", ""), b_id=getattr(victim, "roster_id", ""),
            )
        if getattr(self, "atmosphere", None) is not None:
            self.atmosphere.add_heat(22.0)
        if hasattr(sfx, "play_move_callout"):
            sfx.play_move_callout(attacker.finisher_name, sim_tick=getattr(sfx, "sim_tick", None), actor_id=attacker.slot)
        self.queue_replay(f"SUBMISSION: {attacker.finisher_name}!!")

    def try_tag_double_team(
        self,
        legal_attacker,
        partner,
        defender,
        ring,
        sfx,
        callouts: list[FloatingCallout] | None = None,
    ) -> bool:
        """Pack 07 Tag Team Corner Double-Team (`DOUBLE CLOTHESLINE` <75% mom; `HART ATTACK` >=75% mom!)."""
        if self.is_busy(legal_attacker) or self.is_busy(defender) or legal_attacker.outside_ring or defender.outside_ring:
            return False
        if not in_reach(legal_attacker, defender, 140.0, 56.0):
            return False
        mv = try_corner_double_team(legal_attacker, partner, defender, ring, self.match_mode)
        if mv is None:
            return False

        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = legal_attacker
        it.loser = defender
        it.p1 = legal_attacker
        it.p2 = defender
        it.partner = partner
        it.partner_apron_origin = (partner.x, partner.y, partner.facing)
        partner.role = "active"
        legal_attacker.facing = "R" if defender.x >= legal_attacker.x else "L"
        if mv == "HART ATTACK":
            execute_hart_attack_resources(legal_attacker, self.telemetry)
            legal_attacker.stamina = max(0.0, float(getattr(legal_attacker, "stamina", 100.0)) - 8.0)
            partner.stamina = max(0.0, float(getattr(partner, "stamina", 100.0)) - 5.0)
        else:
            legal_attacker.stamina = max(0.0, float(getattr(legal_attacker, "stamina", 100.0)) - 5.5)
            partner.stamina = max(0.0, float(getattr(partner, "stamina", 100.0)) - 3.0)
        it.start_throw(mv, sfx, self, callouts=callouts, allow_reverse=False)
        self.interactions.append(it)
        return True

    def try_corner_interaction(
        self,
        attacker,
        victim,
        sfx,
        *,
        kind: str = "grapple",
        stick_y: float = 0.0,
        callouts: list[FloatingCallout] | None = None,
    ) -> bool:
        """Pack 06 Corner Turnbuckle Interactions on a `corner_stun` opponent (10-Punch, Stinger Splash/Avalanche, Superplex)."""
        if self.is_busy(attacker) or self.is_busy(victim) or attacker.outside_ring != victim.outside_ring:
            return False
        if getattr(attacker, "ring_zone", "ring") != getattr(victim, "ring_zone", "ring"):
            return False
        if getattr(victim, "state", "") != "corner_stun":
            return False
        max_dx = 172.0 if kind == "splash" else 132.0
        if not in_reach(attacker, victim, max_dx, 54.0):
            return False

        mv = ""
        if kind == "splash":
            if can_use_pack06_move(attacker, "STINGER SPLASH"):
                mv = "STINGER SPLASH"
        else:
            if (float(getattr(victim, "damage", 0.0)) >= 55.0 or stick_y < -0.35) and can_use_pack06_move(attacker, "SUPERPLEX"):
                mv = "SUPERPLEX"
            elif can_use_pack06_move(attacker, "CORNER 10-PUNCH"):
                mv = "CORNER 10-PUNCH"
        if not mv:
            return False

        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = attacker
        it.loser = victim
        it.p1 = attacker
        it.p2 = victim
        attacker.facing = "R" if victim.x >= attacker.x else "L"
        stam_cost = 8.5 if mv == "SUPERPLEX" else (6.2 if mv == "STINGER SPLASH" else 6.0)
        attacker.stamina = max(0.0, float(getattr(attacker, "stamina", 100.0)) - stam_cost)
        it.start_throw(mv, sfx, self, callouts=callouts, allow_reverse=False)
        self.interactions.append(it)
        return True

    def try_midmatch_submission(
        self,
        attacker,
        victim,
        ring,
        sfx,
        force_move: str | None = None,
        callouts: list[FloatingCallout] | None = None,
    ) -> bool:
        """Pack 05 Mid-Match Wear Submission Hold (Boston Crab, Camel Clutch, Abdominal Stretch).

        Strictly `is_midmatch_sub=True`: NEVER consumes finisher momentum == 100 and NEVER
        increments `telemetry.finishers_hit`!
        """
        if self.is_busy(attacker) or self.is_busy(victim) or attacker.outside_ring != victim.outside_ring:
            return False
        if getattr(attacker, "ring_zone", "ring") != getattr(victim, "ring_zone", "ring"):
            return False
        if not attacker.can_act():
            return False
        if not in_reach(attacker, victim, 120.0, 48.0):
            return False
        mv = (force_move or get_available_midmatch_submission(attacker, victim, ring) or "").upper()
        if mv not in PACK05_MIDMATCH_SUBMISSIONS:
            return False

        it = Interaction("submission", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.actor = attacker
        it.victim = victim
        it.move_name = mv
        it.is_midmatch_sub = True
        it.started_from_prone = bool(getattr(victim, "down_prone", False))
        it.anchor_x = victim.x
        it.anchor_y = victim.y
        sub_zone = limb_zone_for_move(mv, getattr(attacker, "ai_style", ""))
        lw_val = victim.limb_wear_for(sub_zone) if hasattr(victim, "limb_wear_for") else 0.0
        it.setup_timed_escape(victim, is_sub=True, limb_wear=lw_val, is_midmatch_sub=True)

        attacker.facing = "R" if victim.x >= attacker.x else "L"
        attacker.start_state("sub_atk")
        victim.start_state("sub_vic")
        attacker.x = victim.x - (24.0 if attacker.facing == "R" else -24.0)
        attacker.y = victim.y + 2.0

        stam_cost, mom_gain = (
            (6.0, 9.0) if mv == "CAMEL CLUTCH" else (
                (5.0, 7.0) if mv == "ABDOMINAL STRETCH" else (5.5, 8.0)
            )
        )
        attacker.stamina = max(0.0, float(getattr(attacker, "stamina", 100.0)) - stam_cost)
        attacker.add_momentum(mom_gain)
        if self.telemetry is not None:
            self.telemetry.record_move(mv)
        sfx.play("grab", x=victim.x)
        if mv == "CAMEL CLUTCH":
            sfx.play("crowd_boo")
        self.flash_banner(f"{mv}!", 1.05)
        if callouts is not None:
            callouts.append(FloatingCallout(f"{mv}!", victim.x, victim.y - 114.0, (255, 224, 92)))
        self.interactions.append(it)
        return True

    def try_finisher(self, attacker, victim, sfx) -> bool:
        if self.is_busy(attacker) or self.is_busy(victim) or attacker.momentum < 100.0 or attacker.outside_ring != victim.outside_ring:
            return False
        if self.match_mode == "TAG TEAM" and not (getattr(attacker, "is_legal", True) and getattr(victim, "is_legal", True)):
            return False
        if not attacker.can_act():
            return False
        if not in_reach(attacker, victim, 148.0, 54.0):
            return False

        attacker.momentum = 0.0
        f_zone = finisher_limb_zone(attacker.finisher_name)
        lw_val = victim.limb_wear_for(f_zone) if hasattr(victim, "limb_wear_for") else 0.0
        victim.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_val)
        victim.since_hit_timer = 0.0
        sfx.play("finisher")
        if getattr(attacker, "alignment", "face") == "heel":
            sfx.play("crowd_boo")
            sfx.play_crowd_pop(0.70)
        else:
            sfx.play_crowd_pop(0.95)
        self.flash_banner(f"{attacker.finisher_name}!", 1.35)

        if attacker.finisher_type == "submission" and self.rules.win_sub and self.match_mode not in ("LADDER", "ROYAL RUMBLE"):
            it = Interaction("submission", self.paired_anims, self.grapple_mode, rng=self.rng)
            it.actor = attacker
            it.victim = victim
            it.move_name = attacker.finisher_name
            it.setup_timed_escape(victim, is_sub=True, limb_wear=lw_val)
            it.anchor_x = victim.x
            it.anchor_y = victim.y
            attacker.facing = "R" if victim.x >= attacker.x else "L"
            attacker.start_state("sub_atk")
            victim.start_state("sub_vic")
            attacker.x = victim.x - (32.0 if attacker.facing == "R" else -32.0)
            attacker.y = victim.y + 4.0
            self._record_submission_finisher_hooks(attacker, victim, sfx)
            self.interactions.append(it)
            return True

        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.winner = attacker
        it.loser = victim
        it.p1 = attacker
        it.p2 = victim
        attacker.facing = "R" if victim.x >= attacker.x else "L"
        move_exec = attacker.finisher_name if attacker.finisher_type != "submission" else "PILEDRIVER"
        it.start_throw(move_exec, sfx, self)
        self.interactions.append(it)
        return True

    def try_grapple(self, initiator, other, sfx, bias: float = 0.0, from_pullup: bool = False) -> bool:
        if self.is_victory:
            return False
        if not from_pullup and (self.is_busy(initiator) or self.is_busy(other)):
            return False
        if initiator.outside_ring != other.outside_ring:
            return False
        if not from_pullup and (other.wakeup_guard > 0.0 or not (initiator.can_act() and other.is_standing())):
            return False
        if not from_pullup:
            ok_grab, used_assist = evaluate_grapple_contact(initiator, other)
            if not ok_grab:
                return False
        else:
            used_assist = False

        it = Interaction("grapple", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.phase = "approach"
        it.used_approach_assist = used_assist
        it.approach_clash_t = 0.085 if used_assist else 0.055
        it.approach_dur = 0.165 if used_assist else 0.110

        # Contextual Rear Waistlock detection (supports both 360° free-facing SIM3D and classic L/R facing!)
        if getattr(initiator, "free_facing", False) and hasattr(initiator, "forward") and hasattr(other, "forward"):
            dx_g, dy_g = other.x - initiator.x, other.y - initiator.y
            d_g = math.hypot(dx_g, dy_g) or 1.0
            ux_g, uy_g = dx_g / d_g, dy_g / d_g
            ifx, ify = initiator.forward()
            ofx, ofy = other.forward()
            # Initiator faces toward victim AND victim faces away from initiator
            is_rear_grab = (
                not from_pullup
                and d_g > 6.0
                and (ux_g * ifx + uy_g * ify) > 0.35
                and (ux_g * ofx + uy_g * ofy) > 0.35
            )
        else:
            init_dir = 1.0 if initiator.facing == "R" else -1.0
            is_rear_grab = (
                not from_pullup
                and initiator.facing == other.facing
                and (other.x - initiator.x) * init_dir > 6.0
            )
        it.grapple_stance = "rear" if is_rear_grab else "front"
        eff_bias = bias + (0.26 if is_rear_grab else 0.0)

        # Put human player in p1 slot if present so meter feels intuitive (+1 = P1)!
        if other.control == "P1" and initiator.control != "P1":
            it.p1, it.p2 = other, initiator
            it.meter = max(-0.85, min(0.85, -eff_bias))
        else:
            it.p1, it.p2 = initiator, other
            it.meter = max(-0.85, min(0.85, eff_bias))
        it.needle_vis = it.meter
        it.ai_mash_timer_1 = self.rng.uniform(0.18, 0.28)
        it.ai_mash_timer_2 = self.rng.uniform(0.18, 0.28)
        it.anchor_x = (it.p1.x + it.p2.x) * 0.5
        it.anchor_y = (it.p1.y + it.p2.y) * 0.5
        it.start_p1 = (it.p1.x, it.p1.y)
        it.start_p2 = (it.p2.x, it.p2.y)
        # Wider readable Collar-and-Elbow spacing (2.08x) matching WWF Royal Rumble silhouette separation!
        sep_mult = 1.38 if is_rear_grab else 2.08
        it.lockup_sep = (getattr(it.p1, "body_rx", 25.0) + getattr(it.p2, "body_rx", 25.0)) * sep_mult
        it.lockup_clashed = False
        # Calibrated tap strength for genuine back-and-forth tug-of-war struggle!
        it.p1_tap_str = 0.115 + 0.055 * max(0.0, (100.0 - it.p1.damage) / 100.0)
        it.p2_tap_str = 0.115 + 0.055 * max(0.0, (100.0 - it.p2.damage) / 100.0)
        it.mash_elapsed = 0.0

        if is_rear_grab:
            # Rear Waistlock: victim stays facing away!
            it.p1.facing = initiator.facing
            it.p2.facing = initiator.facing
        elif it.p1.x <= it.p2.x:
            it.p1.facing, it.p2.facing = "R", "L"
        else:
            it.p1.facing, it.p2.facing = "L", "R"

        if it._has_paired(it.p1, it.p2, "LOCKUP"):
            it.p1.start_state("paired")
            it.p2.start_state("paired")
        else:
            it.p1.start_state("grapple")
            it.p2.start_state("grapple")
        sfx.play("grab", x=it.anchor_x)
        if self.telemetry is not None:
            self.telemetry.grapples_started += 1
        self.interactions.append(it)
        return True

    def try_hair_pullup(self, actor, victim, sfx) -> bool:
        if self.is_busy(actor) or self.is_busy(victim) or not actor.near_downed(victim):
            return False
        it = Interaction("pullup", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.actor = actor
        it.victim = victim
        it.anchor_x = victim.x
        it.anchor_y = victim.y
        it.throw_start_atk = (actor.x, actor.y, actor.z)
        it.throw_start_vic = (victim.x, victim.y, victim.z)
        actor.facing = "R" if victim.x >= actor.x else "L"
        victim.facing = "L" if actor.facing == "R" else "R"
        actor.z = 0.0
        actor.vz = 0.0
        victim.z = 0.0
        victim.vz = 0.0
        victim.down_prone = False
        if it._has_paired(actor, victim, "HAIR PULL"):
            actor.start_state("paired")
            victim.start_state("paired")
        else:
            actor.start_state("pull_atk")
            victim.start_state("pull_vic")
        sfx.play("grab", x=it.anchor_x)
        self.flash_banner("HAIR PULL-UP!", 0.65)
        self.interactions.append(it)
        return True

    def try_pin(self, actor, victim, sfx, *, dirty: bool = False, near_ropes: bool = False) -> bool:
        if self.match_mode in ("LADDER", "ROYAL RUMBLE"):
            return False
        if not self.rules.win_pin:
            self.flash_banner("PINFALLS DISABLED BY CUSTOM RULES!", 0.95)
            return False
        allow_outside = (self.match_mode in ("FALLS COUNT ANYWHERE", "HELL IN A CELL"))
        outside_bad = (actor.outside_ring != victim.outside_ring) if allow_outside else actor.outside_ring
        if self.is_busy(actor) or self.is_busy(victim) or outside_bad or not actor.near_downed(victim):
            return False
        if self.match_mode == "TAG TEAM" and not (getattr(actor, "is_legal", True) and getattr(victim, "is_legal", True)):
            return False
        # Only one active pinfall cover at a time so the Referee counts cleanly!
        if self.active_pin_or_sub() is not None:
            return False
        it = Interaction("pin", self.paired_anims, self.grapple_mode, rng=self.rng)
        it.actor = actor
        it.victim = victim
        it.dirty_pin = bool(dirty)
        it.dirty_pin_label = "FEET ON THE ROPES" if (dirty and near_ropes) else ("PULLING THE TIGHTS" if dirty else "")
        torso_lw = victim.limb_wear_for("torso") if hasattr(victim, "limb_wear_for") else 0.0
        it.setup_timed_escape(victim, is_sub=False, limb_wear=torso_lw * 0.65, dirty_pin=it.dirty_pin)
        it.anchor_x = victim.x
        it.anchor_y = victim.y
        actor.facing = "R" if victim.x >= actor.x else "L"
        victim.facing = "L" if actor.facing == "R" else "R"
        actor.z = 0.0
        actor.vz = 0.0
        victim.z = 0.0
        victim.vz = 0.0
        victim.down_prone = False
        if it._has_paired(actor, victim, "PIN"):
            actor.start_state("paired")
            victim.start_state("paired")
        else:
            actor.start_state("pin_atk")
            victim.start_state("pin_vic")
            fdir = 1.0 if actor.facing == "R" else -1.0
            actor.x = victim.x - fdir * 12.0
            actor.y = victim.y + 6.0
        sfx.play("grab", x=it.anchor_x)
        if it.dirty_pin:
            sfx.play("crowd_boo")
            if getattr(self, "commentary", None) is not None:
                self.commentary.trigger(
                    "dirty_pin", a=actor.name, b=victim.name, move=it.dirty_pin_label,
                    priority=74, a_align=getattr(actor, "alignment", "heel"),
                )
            if getattr(self, "atmosphere", None) is not None:
                self.atmosphere.add_heat(10.0)
            self.flash_banner(f"DIRTY PIN! {it.dirty_pin_label}!!", 1.1)
        else:
            self.flash_banner("PINFALL ATTEMPT!", 0.75)
        if self.telemetry is not None:
            self.telemetry.pins_started += 1
        self.interactions.append(it)
        return True

    def on_button(self, who, btn: str, stick_x: float, stick_y: float, sfx, callouts: list[FloatingCallout] | None = None, defer_contest: bool = False) -> bool:
        it = self.interaction_for(who)
        if it is None:
            return False
        it.on_button(who, btn, stick_x, stick_y, sfx, self, callouts, defer_contest=defer_contest)
        return True

    def flush_contest_inputs(self, sfx, callouts: list[FloatingCallout] | None = None) -> None:
        """Resolve all same-tick deferred grapple contest edges symmetrically."""
        for it in list(self.interactions):
            if not it.done:
                it.flush_pending_contest_inputs(sfx, self, callouts=callouts)

    def record_fall_or_victory(
        self,
        winner,
        loser,
        banner: str,
        wrestlers: list,
        sfx,
        elapsed: float = 0.0,
        reason: str = "pinfall",
    ) -> bool:
        """Handle standard 1-fall, 2-out-of-3 Falls, and Iron Man scoring cleanly. Returns True if match ended."""
        is_iron = self.rules.iron_man_mins > 0 and self.match_mode not in ("ROYAL RUMBLE", "LADDER", "TRAINING")
        is_multi_fall = (self.rules.falls_to_win >= 2) and (not is_iron) and self.match_mode not in ("ROYAL RUMBLE", "LADDER", "TRAINING")

        if (not is_iron and not is_multi_fall) or winner is None:
            self.finalize_victory(winner, loser, banner, wrestlers, sfx, elapsed=elapsed, reason=reason)
            return True

        wtid = int(getattr(winner, "team_id", 0))
        self.falls_score[wtid] = int(self.falls_score.get(wtid, 0)) + 1
        self.falls_history.append({"team_id": wtid, "winner": winner.name, "reason": reason, "time": round(elapsed, 2)})
        f0 = int(self.falls_score.get(0, 0))
        f1 = int(self.falls_score.get(1, 0))

        # Check if this fall finishes the match!
        if is_multi_fall and self.falls_score[wtid] >= self.rules.falls_to_win:
            self.finalize_victory(
                winner, loser, f"2-OUT-OF-3 FALLS WINNER ({f0}-{f1})!!  {winner.name}!",
                wrestlers, sfx, elapsed=elapsed, reason="falls_2_of_3",
            )
            return True
        if is_iron and self.iron_man_overtime:
            self.finalize_victory(
                winner, loser, f"SUDDEN DEATH OT WINNER ({f0}-{f1})!!  {winner.name}!",
                wrestlers, sfx, elapsed=elapsed, reason="iron_man",
            )
            return True

        # Intermediate fall scored: clear interactions, award breather, reset positions cleanly & keep wrestling!
        for it in self.interactions:
            it.done = True
        self.interactions.clear()
        sfx.set_mode("match")
        sfx.play_bell_start()
        sfx.play_crowd_pop(0.95)
        fall_no = len(self.falls_history)
        self.flash_banner(f"FALL #{fall_no} TO {winner.name}!!  (SCORE {f0} - {f1})", 1.85)
        if self.telemetry is not None:
            self.telemetry.record_moment(f"FALL #{fall_no} SCORED BY {winner.name} ({f0}-{f1})!", 74)
        for w in wrestlers:
            if w.role != "active":
                continue
            w.z = 0.0
            w.vz = 0.0
            w.vx = 0.0
            w.vy = 0.0
            w.finisher_stun_timer = 0.0
            w.wakeup_guard = 1.0
            if w is loser:
                w.damage = max(25.0, w.damage - 28.0)
                w.stamina = min(100.0, w.stamina + 30.0)
            w.start_state("idle")
        if winner is not None and loser is not None:
            winner.x, winner.y, winner.facing = 475.0, 385.0, "R"
            loser.x, loser.y, loser.facing = 805.0, 385.0, "L"
            winner.outside_ring = False
            loser.outside_ring = False
            winner.ring_zone = "ring"
            loser.ring_zone = "ring"
            winner.snapshot_prev()
            loser.snapshot_prev()
        return False

    def finalize_victory(self, winner, loser, banner: str, wrestlers: list, sfx, elapsed: float = 0.0, reason: str = "") -> None:
        """Authoritative match completion: guarantees ZERO actors remain locked in any interaction!"""
        hook = getattr(self, "fall_hook", None)
        if hook is not None and reason in ("pinfall", "submission") and hook(winner, loser, reason, sfx):
            return                     # WRC5.5: an elimination match takes the fall and goes on
        self.mode = "victory"
        self.winner = winner
        self.loser = loser
        self.flash_banner(banner, 99.0)
        for it in self.interactions:
            it.done = True
        self.interactions.clear()
        for w in wrestlers:
            w.clear_buffer()
            w.post_interaction_grace_ticks = 0
            if w is winner or (self.match_mode == "TAG TEAM" and winner is not None and w.team_id == winner.team_id):
                w.z = 0.0
                w.vz = 0.0
                if w.state != "celebrate":
                    w.start_state("celebrate")
            elif w is loser and reason in ("pinfall", "submission", "last_man_standing", "tables_match"):
                w.z = 0.0
                w.vz = 0.0
                if w.state != "down":
                    w.start_state("down")
                w.down_duration = 999.0
            elif w.role == "active" and w.state in ("grapple", "paired", "throw_atk", "throw_vic", "pull_atk", "pull_vic", "pin_atk", "pin_vic", "sub_atk", "sub_vic"):
                w.z = 0.0
                w.vz = 0.0
                w.start_state("idle")
        if self.telemetry is not None:
            self.telemetry.match_end_time = elapsed
            self.telemetry.finish_reason = reason or banner

    def update(self, dt: float, ring, ref, sfx, sparks, waves, dusts, callouts, trails, manager_fx_factory, wrestlers: list | None = None, crowd_fx=None, controls_map: dict | None = None, elapsed: float = 0.0) -> tuple[float, float]:
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.cam_zoom_punch > 0.0:
            self.cam_zoom_punch = max(0.0, self.cam_zoom_punch - dt * 0.24)

        if self.mode == "victory":
            if self.winner is not None:
                self.winner.anim_time += dt
            if crowd_fx is not None and hasattr(crowd_fx, "trigger_commentator"):
                crowd_fx.trigger_commentator("cheer", 0.50)
            return 0.0, 0.0

        best_shake_t, best_shake_m = 0.0, 0.0
        self.last_impact_actors: tuple = ()
        self.last_impact_is_finisher: bool = False
        chained: list[tuple] = []
        chained_pins: list[tuple] = []

        for it in list(self.interactions):
            st, sm = it.update(dt, ring, ref, sfx, sparks, waves, dusts, callouts, trails, self, manager_fx_factory, wrestlers=wrestlers, crowd_fx=crowd_fx, controls_map=controls_map)
            if sm > best_shake_m:
                best_shake_t, best_shake_m = st, sm
                self.last_impact_actors = it.participants()
                self.last_impact_is_finisher = (
                    it.move_name in MOVE_DEFS and MOVE_DEFS[it.move_name].get("tier") == "finisher"
                )
            if it.chain_grapple is not None:
                chained.append(it.chain_grapple)
                it.chain_grapple = None
            if it.chain_pin is not None:
                chained_pins.append(it.chain_pin)
                it.chain_pin = None
            if it.match_winner is not None:
                reason = (
                    "dq" if "DISQUALIFICATION" in it.victory_banner else (
                        "ko" if "KNOCKOUT" in it.victory_banner else (
                            "submission" if it.kind == "submission" else "pinfall"
                        )
                    )
                )
                ended = self.record_fall_or_victory(
                    it.match_winner,
                    it.match_loser,
                    it.victory_banner,
                    wrestlers or list(it.participants()),
                    sfx,
                    elapsed=elapsed,
                    reason=reason,
                )
                if ended:
                    break

        self.interactions = [it for it in self.interactions if not it.done]
        if self.mode != "victory":
            for act, vic, bias in chained:
                self.try_grapple(act, vic, sfx, bias=bias, from_pullup=True)
            for act, vic in chained_pins:
                self.try_pin(act, vic, sfx)

        return best_shake_t, best_shake_m

    def draw_paired_32(self, surf: pygame.Surface, outside_only: bool, mat_oy: float = 0.0) -> None:
        for it in self.interactions:
            if it.done:
                continue
            parts = it.participants()
            if not parts:
                continue
            is_out = all(w.outside_ring for w in parts)
            if is_out != outside_only:
                continue
            frame, ax, ay = it.active_paired_frame()
            if frame is None:
                continue
            oy = 0.0 if is_out else mat_oy
            sx = int(ax * 0.5)
            sy = int((ay + oy) * 0.5)
            sw = max(60, int(frame.get_width() * 0.72))
            sh = 14
            shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (16, 16, 22, 80), (0, 0, sw, sh))
            surf.blit(shadow, (sx - sw // 2, sy - sh // 2))
            surf.blit(frame, (sx - frame.get_width() // 2, sy - frame.get_height() + 5))

    def draw_ui(self, surf: pygame.Surface, font: pygame.font.Font, big_font: pygame.font.Font, multi_man: bool = False, camera=None, hide_victory_sub: bool = False) -> None:
        for it in self.interactions:
            it.draw_ui(surf, font, big_font, multi_man=multi_man, camera=camera, grapple_loadout_mode=self.grapple_loadout_mode)

        if self.banner_timer > 0.0 and self.banner_text:
            has_capsule = any(not it.done and it.kind == "grapple" and it.phase in ("approach", "mash") for it in self.interactions)
            # Keep clear vertical separation from the top-center scorebug and the grapple meter + status plate (y=56..118)!
            by = 124 if (has_capsule and not multi_man) else (84 if multi_man else 60)
            accent = self.winner.color if self.winner is not None else THEME["accent"]
            pill = headline_plate(surf, self.banner_text, WINDOW_W // 2, by, 26, accent)
            if self.mode == "victory" and not hide_victory_sub:
                sub = tracked("START / ENTER: RESULTS     R: REMATCH     ESC: MENU", 11, (220, 220, 228), 2)
                surf.blit(sub, (WINDOW_W // 2 - sub.get_width() // 2, pill.bottom + 6))


# 3D sim style: run every interaction's classic x-axis rules inside a per-pair rotated frame.
import pair_frame  # noqa: E402

pair_frame.install(Interaction, MatchManager)
sim_grapple.install_logging(Interaction)
sim_grapple.install_throw_pacing(Interaction)
