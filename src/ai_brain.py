"""Phase 5: Fair, Profiled, Input-Equivalent Wrestling AI Brain.

Principles:
  - AI operates under the EXACT same eligibility & action pipeline (`btn`, `stick_x`, `stick_y`) as humans.
  - Measurable reaction delays prevent frame-1 superhuman parries or instant pin saves.
  - Difficulty profiles (`EASY`, `NORMAL`, `HARD`) scale reaction time, defense, pressure rhythm, and contest skill.
  - Pressure burst caps + neutral spacing breathers prevent permanent pressure loops.
  - Movement deadbands & target commit hysteresis prevent jitter oscillation and off-screen targeting.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random

import mat_work
from combat_rules import (
    check_heavy_lift_strain,
    finisher_limb_zone,
    limb_zone_for_move,
)
from moves import MOVE_DEFS, resolve_grapple_move
from match_action import archetype_of
from roster import ROSTER_BY_ID

AI_DIFFICULTIES: tuple[str, ...] = ("EASY", "NORMAL", "HARD")

# Visible arena world bounds — AI will never lock onto off-screen/eliminated ghosts
ARENA_MIN_X, ARENA_MAX_X = 36.0, 1244.0
ARENA_MIN_Y, ARENA_MAX_Y = 230.0, 686.0


@dataclass(frozen=True)
class AIDifficultyProfile:
    name: str
    reaction_delay_s: float    # Minimum perception delay before blocking an incoming strike
    decision_min_s: float
    decision_max_s: float
    attack_cd_mult: float      # Scales cooldown between offensive actions
    guard_prob: float          # Base guard chance once threat is perceived
    max_pressure_burst: int    # Max consecutive offensive swings before taking a neutral breather
    breather_s: float          # Brief spacing reset after a pressure burst
    mash_min_s: float          # Grapple / Rope-Elim CPU mash cadence bounds
    mash_max_s: float
    timing_err_scale: float    # Grapple TIMING sweet-spot inaccuracy multiplier
    pin_save_delay_s: float    # Reaction delay before apron partner sprints in to save teammate
    rumble_elim_prob: float    # Probability of attempting rope elimination when foe is on ropes


AI_PROFILES: dict[str, AIDifficultyProfile] = {
    "EASY": AIDifficultyProfile(
        name="EASY",
        reaction_delay_s=0.26,
        decision_min_s=0.30,
        decision_max_s=0.56,
        attack_cd_mult=1.35,
        guard_prob=0.14,
        max_pressure_burst=2,
        breather_s=0.65,
        mash_min_s=0.25,
        mash_max_s=0.38,
        timing_err_scale=1.35,
        pin_save_delay_s=1.05,
        rumble_elim_prob=0.28,
    ),
    "NORMAL": AIDifficultyProfile(
        name="NORMAL",
        reaction_delay_s=0.14,
        decision_min_s=0.18,
        decision_max_s=0.34,
        attack_cd_mult=0.92,
        guard_prob=0.34,
        max_pressure_burst=4,
        breather_s=0.32,
        mash_min_s=0.16,
        mash_max_s=0.26,
        timing_err_scale=0.95,
        pin_save_delay_s=0.58,
        rumble_elim_prob=0.48,
    ),
    "HARD": AIDifficultyProfile(
        name="HARD",
        reaction_delay_s=0.09,
        decision_min_s=0.12,
        decision_max_s=0.24,
        attack_cd_mult=0.72,
        guard_prob=0.48,
        max_pressure_burst=5,
        breather_s=0.22,
        mash_min_s=0.11,
        mash_max_s=0.19,
        timing_err_scale=0.60,
        pin_save_delay_s=0.36,
        rumble_elim_prob=0.66,
    ),
    # the 3D game's top level (the 2D game's F5 cycle stays EASY / NORMAL / HARD: AI_DIFFICULTIES)
    "LEGEND": AIDifficultyProfile(
        name="LEGEND",
        reaction_delay_s=0.06,
        decision_min_s=0.08,
        decision_max_s=0.18,
        attack_cd_mult=0.56,
        guard_prob=0.60,
        max_pressure_burst=6,
        breather_s=0.16,
        mash_min_s=0.09,
        mash_max_s=0.15,
        timing_err_scale=0.42,
        pin_save_delay_s=0.26,
        rumble_elim_prob=0.78,
    ),
}



def _near(ai, dx: float, dy: float, max_dx: float, max_dy: float) -> bool:
    """Range gate: classic separate x/depth limits; free facing (3D sim style) a true radius."""
    if getattr(ai, "free_facing", False):
        return math.hypot(dx, dy) <= max_dx
    return abs(dx) <= max_dx and abs(dy) <= max_dy


def _face(ai, dx: float, dy: float) -> None:
    """Face a target offset: classic L/R by x (dx >= 0 faces R); free facing aims straight at it."""
    if getattr(ai, "free_facing", False):
        if abs(dx) + abs(dy) > 1e-6:
            ai.set_facing_angle(math.atan2(dy, dx))
        return
    ai.facing = "R" if dx >= 0 else "L"

def normalize_difficulty(name: str | None) -> str:
    up = str(name or "NORMAL").strip().upper()
    return up if up in AI_PROFILES else "NORMAL"


def get_ai_profile(name: str | None) -> AIDifficultyProfile:
    return AI_PROFILES[normalize_difficulty(name)]


@dataclass
class AIDecision:
    """Identical input surface to a human controller: held stick/guard + optional edge button."""

    move_x: float = 0.0
    move_y: float = 0.0
    blocking: bool = False
    btn: str = ""
    stick_x: float = 0.0
    stick_y: float = 0.0


def _in_visible_arena(w) -> bool:
    if getattr(w, "free_facing", False):
        # SIM 3D: the camera follows the action over the whole square ring and ringside floor
        from sim_style import CENTER_X, CENTER_Y, FLOOR_HALF
        return abs(w.x - CENTER_X) <= FLOOR_HALF and abs(w.y - CENTER_Y) <= FLOOR_HALF
    return ARENA_MIN_X <= w.x <= ARENA_MAX_X and ARENA_MIN_Y <= w.y <= ARENA_MAX_Y


def _steer_toward(dx: float, dy: float, dead_x: float = 18.0, dead_y: float = 12.0) -> tuple[float, float]:
    """Deadbanded directional steering preventing 1-pixel oscillation jitter."""
    mx = 1.0 if dx > dead_x else (-1.0 if dx < -dead_x else 0.0)
    my = 1.0 if dy > dead_y else (-1.0 if dy < -dead_y else 0.0)
    return mx, my


def _goes_for_breakup(ai, it) -> bool:
    """One roll per CPU per pin for whether it gets there to break the pin up, less likely the more hurt
    it is (85 % fresh, 35 % at 100 damage). It used to be every time, so a Triple Threat with all three
    men at 100 damage ran 30 minutes on broken pins (match_harness seed 1003, WRC2.4). Submissions are
    always broken up: they last long enough to get there."""
    if getattr(it, "kind", "") != "pin":
        return True
    rolls = it.__dict__.setdefault("cpu_breakup_rolls", {})
    if id(ai) not in rolls:
        p = 0.85 - 0.5 * min(100.0, float(getattr(ai, "damage", 0.0))) / 100.0
        rolls[id(ai)] = it.rng.random() < p
    return rolls[id(ai)]


def _choose_ai_target(ai, enemies: list, match, rumble, dt: float, everyone: list | None = None,
                      ring=None) -> object | None:
    """Pick an on-screen valid enemy with commit hysteresis & crowding dispersion."""
    visible = [e for e in enemies if e.role == "active" and _in_visible_arena(e)]
    if not visible:
        return None
    same_zone = [e for e in visible if e.outside_ring == ai.outside_ring]
    pool = same_zone if same_zone else visible

    # a pin this CPU won't get to in time (see _goes_for_breakup): leave both men alone
    if rumble is None or not getattr(rumble, "active", False):
        skip: set = set()
        for e in pool:
            it = match.interaction_for(e) if hasattr(match, "interaction_for") else None
            if it is None or it.kind != "pin" or it.involves(ai) or it.done:
                continue
            if not _goes_for_breakup(ai, it):
                skip.update((it.actor, it.victim))
        if skip:
            pool = [e for e in pool if e not in skip]
            if not pool:
                return None

    # Prefer free enemies over ones locked in throws unless all are busy
    free_pool = [
        e for e in pool
        if not match.is_busy(e) and (rumble is None or not rumble.is_in_elim(e))
    ]
    cands = free_pool if free_pool else pool

    # Respect sticky target commitment timer to eliminate oscillation in 4-6 man brawls
    hold_t = getattr(ai, "ai_target_hold_timer", 0.0)
    if hold_t > 0.0 and ai.target in cands:
        ai.ai_target_hold_timer = max(0.0, hold_t - dt)
        return ai.target

    # WRC7.3 pairing off: with three or more men in, a man already taken by others costs more, so the
    # brawl splits into pairs instead of three on one (unless he is the win: see `steal`)
    others = [w for w in (everyone or ()) if w is not ai and w.role == "active"
              and not getattr(w, "eliminated", False) and getattr(w, "target", None) is not None]
    crowd = {}
    if len(cands) >= 2 and len(others) >= 2:
        for w in others:
            crowd[id(w.target)] = crowd.get(id(w.target), 0) + 1

    def _score(e) -> float:
        d = math.hypot(e.x - ai.x, (e.y - ai.y) * 1.8)
        # In Royal Rumble, prioritize hurt fighters who are near the ropes (WRC7.3: near them, not anywhere)
        rope_bonus = 0.0
        if rumble is not None and rumble.active and e.damage >= 45.0:
            near = True
            if ring is not None and hasattr(rumble, "rope_side_for"):
                try:
                    near = rumble.rope_side_for(e, ring) is not None
                except Exception:
                    near = True
            rope_bonus = -90.0 if near else -25.0
        pair = 70.0 * max(0, crowd.get(id(e), 0) - (1 if e is ai.target else 0)) if crowd else 0.0
        sticky = -32.0 if e is ai.target else 0.0
        # Multi-man pinfall matches: a beaten man lying free on the mat is the win, so go cover him.
        # Without this a CPU broke up a pin and then kicked the pinner forever while the beaten man lay
        # there, and the pinner re-covered at once: 430 broken pins in 6 minutes (match_harness, WRC2.4).
        steal = 0.0
        if (len(cands) >= 2 and (rumble is None or not rumble.active)
                and getattr(getattr(match, "rules", None), "win_pin", True)
                and str(getattr(e, "state", "")) == "down" and float(getattr(e, "damage", 0.0)) >= 60.0
                and e.outside_ring == ai.outside_ring):
            steal = -260.0
        return d + rope_bonus + sticky + steal + (0.0 if steal else pair)

    best = min(cands, key=_score)
    if best is not ai.target:
        ai.ai_target_hold_timer = 0.55
    ai.target = best
    return best


def choose_ai_grapple_button(
    attacker,
    defender,
    *,
    stance: str = "front",
    grapple_loadout_mode: str = "CLASSIC",
    match_mode: str = "SINGLES",
    rules=None,
    ref=None,
    anchor_x: float = 640.0,
    rng: random.Random | None = None,
) -> tuple[str, float, float]:
    """Sprint 2 Ring-General CPU Grapple Selection: style, alignment, limb-target, ref & weight aware!

    Replaces blind random `rng.choice(("A","B","X","Y"))` while staying 100% input-equivalent.
    Returns `(btn, stick_x, stick_y)`.
    """
    _r = rng if rng is not None else random
    buttons = ("A", "B", "X", "Y")
    whip_dir = -1.0 if anchor_x < 640.0 else 1.0
    if attacker is None or defender is None:
        return _r.choice(buttons), whip_dir, 0.0

    use_sig = (grapple_loadout_mode == "SIGNATURE")
    r_ent = ROSTER_BY_ID.get(getattr(attacker, "roster_id", ""))
    style_s = getattr(attacker, "ai_style", "allrounder")
    align = getattr(attacker, "alignment", "face")
    trait = getattr(attacker, "trait", "")
    is_heel_or_dirty = (align == "heel" or trait == "dirty_heel" or style_s == "dirty_tech")
    atk_wc = getattr(attacker, "weight_class", "heavy")
    def_wc = getattr(defender, "weight_class", "heavy")
    atk_stam = float(getattr(attacker, "stamina", 100.0))
    def_dmg = float(getattr(defender, "damage", 0.0))
    target_limb = finisher_limb_zone(getattr(attacker, "finisher_name", ""))

    dq_on = bool(
        (rules is None or getattr(rules, "dq_enabled", True))
        and match_mode in ("SINGLES", "TAG TEAM")
    )
    ref_watching = bool(ref is not None and ref.is_watching(attacker.x, attacker.y))
    dq_warns = int(getattr(ref, "dq_warnings", {}).get(id(attacker), 0)) if ref is not None else 0

    weights: list[tuple[str, float]] = []
    for b in buttons:
        mv = resolve_grapple_move(
            b,
            wrestler_id=getattr(attacker, "roster_id", None),
            target_damage=def_dmg,
            roster_entry=r_ent,
            stance=stance,
            use_signature_loadout=use_sig,
        )
        mdef = MOVE_DEFS.get(mv, {})
        tier = str(mdef.get("tier", "neutral"))
        is_foul = bool(mdef.get("is_foul", False))
        score = 2.0

        # Avoid predictable TOO HEAVY lift strain when fatigued cruiser vs fresh giant!
        if check_heavy_lift_strain(atk_wc, def_wc, mv, atk_stam, def_dmg):
            score -= 1.85

        # Royal Rumble: strongly favor whipping weakened foes toward the nearest rope!
        if mv == "IRISH WHIP":
            if match_mode == "ROYAL RUMBLE" and def_dmg >= 45.0:
                score += 5.5
            elif def_dmg < 33.0:
                score += 0.9 if style_s in ("highflyer", "allrounder", "striker") else 0.3
            elif def_dmg >= 75.0:
                score -= 1.1  # Finish stretch: go for impact instead of endless whips!
        else:
            # 3-Act pacing: escalate heavy & critical impact late in the bout
            if def_dmg >= 72.0:
                if tier in ("critical", "heavy"):
                    score += 2.6
            elif def_dmg < 33.0:
                if tier == "neutral":
                    score += 0.8

            # Limb-wear storytelling synergy (e.g. Bret/Flair target legs; Austin/HBK target head!)
            mv_limb = limb_zone_for_move(mv, style_s)
            if mv_limb == target_limb:
                score += 2.2

            # Style flavor affinities
            if style_s == "powerhouse" and mv in ("POWERBOMB", "BODY SLAM", "SPINEBUSTER", "F5", "RAZOR'S EDGE"):
                score += 1.6
            elif style_s == "technical" and mv in ("VERTICAL SUPLEX", "SUPLEX", "BACKBREAKER", "ATOMIC DROP", "PILEDRIVER"):
                score += 1.6
            elif style_s in ("brawler", "striker") and mv in ("DDT", "HEADBUTT", "SPINEBUSTER", "SWINGING NECKBREAKER", "SPEAR"):
                score += 1.4
            elif style_s == "highflyer" and mv in ("HIP TOSS", "DDT", "SWINGING NECKBREAKER", "SPEAR"):
                score += 1.3

            # Ref-aware Heel Dirty Tactics!
            if is_foul:
                if is_heel_or_dirty:
                    if (not dq_on) or (not ref_watching):
                        score += 4.5  # Ref isn't looking or No DQ -> capitalize with dirty trick!
                    elif dq_warns >= 1:
                        score -= 1.75  # Already on 1 warning while ref watches -> play smart!
                    else:
                        score += 0.5
                else:
                    score -= 1.0  # Clean babyfaces rarely cheat

        weights.append((b, max(0.12, score)))

    total = sum(w for _, w in weights)
    pick = _r.random() * total
    acc = 0.0
    chosen_b = "A"
    for b, w in weights:
        acc += w
        if pick <= acc:
            chosen_b = b
            break
    return chosen_b, whip_dir, 0.0


def _nearest_ringside_weapon(ai, ring) -> tuple[float, float, float] | None:
    """Return (wx, wy, dist) to the closest available ringside weapon, or None."""
    cands: list[tuple[float, float]] = []
    if getattr(ring, "chair_available", False):
        cands.append(ring.chair_pos)
    if getattr(ring, "kendo_available", False):
        cands.append(ring.kendo_pos)
    if getattr(ring, "bell_hammer_available", False):
        cands.append(ring.bell_hammer_pos)
    if not cands:
        return None
    best_x, best_y = min(cands, key=lambda pt: math.hypot(pt[0] - ai.x, pt[1] - ai.y))
    return best_x, best_y, math.hypot(best_x - ai.x, best_y - ai.y)


def decide_ai(
    ai,
    wrestlers: list,
    match,
    ring,
    dt: float,
    *,
    difficulty: str = "NORMAL",
    ladder=None,
    belt=None,
    rumble=None,
    tag_corner_in: dict | None = None,
    rng: random.Random | None = None,
    ref=None,
    action_director=None,
) -> AIDecision:
    """Compute fair, input-equivalent Ring-General AI decision for one 60 Hz tick without mutating other actors."""
    _r = rng if rng is not None else random
    prof = get_ai_profile(difficulty)
    corner_map = tag_corner_in or {0: (294.0, 278.0), 1: (986.0, 278.0)}

    # Ensure Phase 5 & Sprint 2 AI perception / pacing attributes exist on any Wrestler instance
    if not hasattr(ai, "ai_threat_seen_t"):
        ai.ai_threat_seen_t = 0.0
        ai.ai_pressure_count = 0
        ai.ai_breather_timer = 0.0
        ai.ai_target_hold_timer = 0.0
        ai.ai_wakeup_cd = 0.0
    if not hasattr(ai, "ai_bailout_cd"):
        ai.ai_bailout_cd = 0.0
        ai.ai_bailout_stall_t = 0.0
        ai.ai_weapon_fetch_cd = 0.0

    # Decrement timers
    ai.ai_decision_timer = max(0.0, ai.ai_decision_timer - dt)
    ai.ai_attack_cooldown = max(0.0, ai.ai_attack_cooldown - dt)
    ai.ai_breather_timer = max(0.0, ai.ai_breather_timer - dt)
    beat = getattr(ai, "post_move_beat", 0.0)
    if beat > 0.0:
        # RC4: after landing a big move the CPU takes a beat (pose, catch a breath) before acting
        ai.post_move_beat = max(0.0, beat - dt)
        ai.ai_attack_cooldown = max(ai.ai_attack_cooldown, ai.post_move_beat)
    ai.ai_wakeup_cd = max(0.0, ai.ai_wakeup_cd - dt)
    ai.ai_bailout_cd = max(0.0, ai.ai_bailout_cd - dt)
    ai.ai_bailout_stall_t = max(0.0, ai.ai_bailout_stall_t - dt)
    ai.ai_weapon_fetch_cd = max(0.0, ai.ai_weapon_fetch_cd - dt)

    if match.is_victory or ai.role != "active":
        ai.ai_threat_seen_t = 0.0
        return AIDecision()
    if match.is_busy(ai) or (rumble is not None and rumble.is_in_elim(ai)):
        ai.ai_threat_seen_t = 0.0
        return AIDecision()

    # Fair active ground wake-up recovery (same mash button & 35% cap as humans!)
    if ai.state == "down_roll":
        return AIDecision()
    if ai.state == "down":
        if mat_work.on(ai):                              # WRC48: out from under a drop, a stomp or a dive
            way = mat_work.cpu_roll(ai, wrestlers, dt, _r)
            if way is not None:
                return AIDecision(move_x=way[0], move_y=way[1])
        if ai.ai_wakeup_cd <= 0.0:
            ai.ai_wakeup_cd = _r.uniform(prof.mash_min_s * 1.4, prof.mash_max_s * 1.7)
            return AIDecision(btn="A")
        return AIDecision()

    if ai.ai_block_timer > 0.0:
        ai.ai_block_timer = max(0.0, ai.ai_block_timer - dt)
        return AIDecision(blocking=True)

    enemies = [w for w in wrestlers if w is not ai and w.role == "active" and w.team_id != ai.team_id]
    if not enemies:
        return AIDecision()

    style_s = getattr(ai, "ai_style", "allrounder")
    align = getattr(ai, "alignment", "face")
    trait = getattr(ai, "trait", "")
    wc = getattr(ai, "weight_class", "heavy")
    arch = archetype_of(ai)
    stalemate = float(action_director.pacing.stalemate_pressure) if action_director is not None else 0.0
    spirit_on = bool(action_director is not None and action_director.pacing.has_fighting_spirit(ai))
    is_heel_or_dirty = (align == "heel" or trait == "dirty_heel" or style_s == "dirty_tech")
    is_surging = (
        getattr(ai, "comeback_surge_timer", 0.0) > 0.0
        or getattr(ai, "hot_tag_timer", 0.0) > 0.0
        or spirit_on
    )
    cd_scale = prof.attack_cd_mult * (0.72 if is_surging else 1.0) * (1.0 - 0.35 * stalemate)

    # ---- 1. LADDER MATCH OBJECTIVES (routed through standard A / B / X / Y / RING edges!) ----
    if ladder is not None and belt is not None and not belt.taken:
        if ai.state == "ladder_climb":
            return AIDecision(move_y=-1.0)
        if ai.state == "ladder_top":
            other_cl = ladder.other_climber(ai)
            if other_cl is not None and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.55 * prof.attack_cd_mult
                return AIDecision(btn="A")
            if ladder.under_belt():
                if ai.ai_attack_cooldown <= 0.0:
                    ai.ai_attack_cooldown = 0.32 * prof.attack_cd_mult
                    return AIDecision(move_y=-1.0, btn="A")
                return AIDecision(move_y=-1.0)
            if enemies[0].state == "down":
                return AIDecision(btn="B")
            return AIDecision(move_y=1.0)

        rival_climbing = any(e.state in ("ladder_climb", "ladder_top") for e in enemies)
        if rival_climbing and ladder.state == "standing":
            dx, dy = ladder.x - ai.x, ladder.y - ai.y
            if ladder.near_base(ai.x, ai.y, radius=105.0) and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.85 * prof.attack_cd_mult
                return AIDecision(btn="X" if _r.random() < 0.65 else "Y")
            mx, my = _steer_toward(dx, dy, 12.0, 10.0)
            return AIDecision(move_x=mx, move_y=my)

        if ladder.state == "carried" and ladder.carrier is ai:
            e0 = enemies[0]
            if e0.is_standing() and math.hypot(e0.x - ai.x, e0.y - ai.y) <= 136.0 and ai.ai_attack_cooldown <= 0.0:
                _face(ai, e0.x - ai.x, e0.y - ai.y)
                ai.ai_attack_cooldown = 0.72 * prof.attack_cd_mult
                return AIDecision(btn="A")
            dx, dy = 640.0 - ai.x, 340.0 - ai.y
            if math.hypot(dx, dy) <= 95.0 and ai.can_act():
                ai.ai_attack_cooldown = 0.50 * prof.attack_cd_mult
                return AIDecision(btn="Y")
            mx, my = _steer_toward(dx, dy, 14.0, 12.0)
            return AIDecision(move_x=mx, move_y=my)

        if enemies[0].state == "down" and enemies[0].damage >= 42.0 and ai.can_act():
            dx, dy = ladder.x - ai.x, ladder.y - ai.y
            if ladder.state == "standing" and ladder.under_belt():
                if ladder.near_base(ai.x, ai.y, radius=105.0) and ai.ai_attack_cooldown <= 0.0:
                    ai.ai_attack_cooldown = 0.70 * prof.attack_cd_mult
                    return AIDecision(btn="Y")
                mx, my = _steer_toward(dx, dy, 12.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)
            if ladder.state == "floor_flat":
                if ladder.near_base(ai.x, ai.y, radius=108.0) and ai.ai_attack_cooldown <= 0.0:
                    ai.ai_attack_cooldown = 0.55 * prof.attack_cd_mult
                    return AIDecision(btn="X")
                mx, my = _steer_toward(dx, dy, 12.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)

    # ---- 2. STEEL CAGE OBJECTIVES (same Y climb / A dive / X yank as humans!) ----
    if ring.steel_cage:
        if ai.state == "cage_climb":
            return AIDecision(move_y=-1.0)
        if ai.state == "cage_top":
            if ai.state_time >= 0.42:
                return AIDecision(btn="A")
            return AIDecision()

        climbers = [e for e in enemies if e.state in ("cage_climb", "cage_top")]
        if climbers:
            cl = climbers[0]
            ai.target = cl
            dx, dy = cl.x - ai.x, cl.y - ai.y
            if _near(ai, dx, dy, 92.0, 58.0) and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.68 * prof.attack_cd_mult
                return AIDecision(btn="X")
            mx, my = _steer_toward(dx, dy, 12.0, 10.0)
            return AIDecision(move_x=mx, move_y=my)

        primary = enemies[0]
        cage_climb_rate = 0.14 if wc == "super_heavy" else 0.45
        if primary.state == "down" and 45.0 <= primary.damage < 82.0 and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
            if ring.nearest_cage_wall(ai.x, ai.y) is not None and _r.random() < dt * cage_climb_rate:
                ai.ai_attack_cooldown = 1.4
                return AIDecision(btn="Y")

    # ---- 3. TAG TEAM OBJECTIVES (Illegal Partner Pin Save & Retreat + Wounded Legal Tag-Out!) ----
    if ring.tag_team:
        if not ai.is_legal:
            pin_it = match.active_pin_or_sub()
            if not ai.returning_to_apron and pin_it is not None and pin_it.actor is not None and pin_it.actor.team_id != ai.team_id:
                tgt_p = pin_it.actor
                dx, dy = tgt_p.x - ai.x, tgt_p.y - ai.y
                if _near(ai, dx, dy, 116.0, 42.0) and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
                    _face(ai, dx, dy)
                    ai.ai_attack_cooldown = 0.48 * prof.attack_cd_mult
                    return AIDecision(btn="B")
                mx, my = _steer_toward(dx, dy, 12.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)
            cx, cy = corner_map.get(ai.team_id, (294.0, 278.0))
            mx, my = _steer_toward(cx - ai.x, cy - ai.y, 10.0, 10.0)
            return AIDecision(move_x=mx, move_y=my)

        partner = next((w for w in wrestlers if w is not ai and w.team_id == ai.team_id), None)
        if partner is not None and partner.role == "apron" and ai.tag_cooldown <= 0.0:
            if ai.damage >= 62.0 and partner.damage <= ai.damage - 18.0 and not ai.outside_ring and ai.can_act():
                cx, cy = corner_map.get(ai.team_id, (294.0, 278.0))
                dx, dy = cx - ai.x, cy - ai.y
                if math.hypot(dx, dy) <= 118.0:
                    ai.ai_attack_cooldown = 0.6
                    return AIDecision(btn="RING")
                mx, my = _steer_toward(dx, dy, 12.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)

        # WRC7.2: a double-team: with the partner on the apron and the opponent worked over near our
        # corner, grab him there (handle_action turns a grapple with either man at the own corner
        # into DOUBLE CLOTHESLINE / HART ATTACK). Gives up after 3.5 s; 10 s between tries.
        opp = ai.target if ai.target is not None and ai.target.team_id != ai.team_id else None
        ai.__dict__.setdefault("dbl_cd", 6.0)
        ai.dbl_cd = max(0.0, ai.dbl_cd - dt)
        if (partner is not None and partner.role == "apron" and opp is not None and ai.can_act()
                and not ai.outside_ring and not opp.outside_ring and opp.role == "active"
                and str(opp.state) in ("idle", "walk", "hit", "dizzy", "block", "body_hit")
                and not match.is_busy(ai) and not match.is_busy(opp)
                and (ai.dbl_cd <= 0.0 or ai.__dict__.get("dbl_t", 0.0) > 0.0)
                and (opp.damage >= 20.0 or str(opp.state) == "dizzy")
                and math.hypot(opp.x - ai.x, opp.y - ai.y) < 240.0
                and hasattr(ring, "is_near_team_corner")
                # only when he is already near our corner (a dizzy man doesn't follow you there)
                and ring.is_near_team_corner(opp.x, opp.y, ai.team_id, radius=230.0)):
            ai.dbl_t = ai.__dict__.get("dbl_t", 0.0) + dt
            if ai.dbl_t > 3.5:
                ai.dbl_t, ai.dbl_cd = 0.0, 10.0
            else:
                dx, dy = opp.x - ai.x, opp.y - ai.y
                at_corner = ring.is_near_team_corner(ai.x, ai.y, ai.team_id) or ring.is_near_team_corner(opp.x, opp.y, ai.team_id)
                if at_corner and _near(ai, dx, dy, 136.0, 52.0):
                    if ai.ai_attack_cooldown <= 0.0:
                        _face(ai, dx, dy)
                        ai.ai_attack_cooldown = 0.6 * prof.attack_cd_mult
                        ai.dbl_t, ai.dbl_cd = 0.0, 10.0
                        return AIDecision(btn="X")
                    return AIDecision()
                if at_corner:                       # he is in the corner: close in on him
                    mx, my = _steer_toward(dx, dy, 10.0, 10.0)
                    return AIDecision(move_x=mx, move_y=my, blocking=False)
                cx, cy = corner_map.get(ai.team_id, (294.0, 278.0))
                mx, my = _steer_toward(cx - ai.x, cy - ai.y, 10.0, 10.0)
                return AIDecision(move_x=mx, move_y=my, blocking=False)
        elif ai.__dict__.get("dbl_t", 0.0) > 0.0:
            ai.dbl_t, ai.dbl_cd = 0.0, max(ai.dbl_cd, 6.0)     # the chance passed

    # ---- 4. MULTI-MAN PIN/SUB BREAKUP SAVE ----
    pin_it = match.active_pin_or_sub()
    if pin_it is not None and pin_it.actor is not None and pin_it.actor.team_id != ai.team_id and not pin_it.involves(ai)             and _goes_for_breakup(ai, pin_it):
        target = pin_it.actor
        ai.target = target
        if ai.outside_ring != target.outside_ring and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
            ai.ai_attack_cooldown = 0.8
            return AIDecision(btn="RING")
        dx, dy = target.x - ai.x, target.y - ai.y
        if _near(ai, dx, dy, 116.0, 42.0) and ai.can_act() and ai.ai_attack_cooldown <= 0.0:
            _face(ai, dx, dy)
            ai.ai_attack_cooldown = 0.48 * prof.attack_cd_mult
            return AIDecision(btn="B" if _r.random() < 0.55 else "A")
        mx, my = _steer_toward(dx, dy, 12.0, 10.0)
        return AIDecision(move_x=mx, move_y=my)

    # ---- 5. ROYAL RUMBLE ROPE ELIMINATION PRIORITY (ELIMINATE NEAR ROPES, CHASE ROPE TARGETS, OR ASSIST!) ----
    if rumble is not None and rumble.active and ai.can_act():
        # WRC7.3 ropes awareness: a hurt man on the ropes with nobody on him steps back to the middle
        if (ai.damage >= 45.0 and not ai.outside_ring and not rumble.is_in_elim(ai)
                and rumble.rope_side_for(ai, ring) is not None
                and not any(_near(ai, e.x - ai.x, e.y - ai.y, 120.0, 46.0) for e in enemies if e.role == "active")):
            cx = 0.5 * (ring.bounds_at_y(ai.y)[0] + ring.bounds_at_y(ai.y)[1])
            cy = 0.5 * (ring.min_y + ring.max_y)
            mx, my = _steer_toward(cx - ai.x, cy - ai.y, 10.0, 10.0)
            return AIDecision(move_x=mx, move_y=my)
        rope_targets = [
            e for e in enemies
            if not match.is_busy(e) and not rumble.is_in_elim(e) and rumble.rope_side_for(e, ring) is not None
        ]
        if rope_targets:
            rope_targets.sort(key=lambda e: math.hypot(e.x - ai.x, e.y - ai.y) - e.damage * 1.4)
            rt = rope_targets[0]
            if _near(ai, rt.x - ai.x, rt.y - ai.y, 130.0, 50.0) and ai.ai_attack_cooldown <= 0.0:
                elim_p = min(0.95, prof.rumble_elim_prob + (0.32 if rt.damage >= 50.0 else 0.0))
                if _r.random() < elim_p:
                    _face(ai, rt.x - ai.x, rt.y - ai.y)
                    ai.target = rt
                    ai.ai_attack_cooldown = 0.68 * prof.attack_cd_mult
                    return AIDecision(btn="X")
            elif rt.damage >= 45.0 and math.hypot(rt.x - ai.x, rt.y - ai.y) <= 290.0:
                # Actively sprint/close in on a damaged opponent hanging near the ropes!
                ai.target = rt
                mx, my = _steer_toward(rt.x - ai.x, rt.y - ai.y, 12.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)
        # Opportunistically strike a wounded victim already hanging over the ropes!
        if ai.ai_attack_cooldown <= 0.0:
            for el in getattr(rumble, "active_elims", ()):
                if not el.done and el.victim.team_id != ai.team_id and not el.involves(ai):
                    if _near(ai, el.victim.x - ai.x, el.victim.y - ai.y, 105.0, 44.0) and _r.random() < 0.50:
                        _face(ai, el.victim.x - ai.x, el.victim.y - ai.y)
                        ai.ai_attack_cooldown = 0.62 * prof.attack_cd_mult
                        return AIDecision(btn="B")

    # ---- 6. STANDARD TARGET SELECTION (ON-SCREEN + HYSTERESIS + FREE-ENEMY PREFERENCE) ----
    target = _choose_ai_target(ai, enemies, match, rumble, dt, everyone=wrestlers, ring=ring)
    if target is None:
        return AIDecision()

    # Sprint 2: Ringside weapon fetching (in NO DQ or behind a bumped referee for Heels!)
    match_mode_s = getattr(match, "match_mode", "SINGLES")
    dq_enabled = bool(getattr(getattr(match, "rules", None), "dq_enabled", True)) and match_mode_s in ("SINGLES", "TAG TEAM")
    ref_blind = (ref is None or not ref.is_watching(ai.x, ai.y))
    wpn_allowed = (
        (match_mode_s == "NO DQ" or not dq_enabled or (is_heel_or_dirty and ref is not None and getattr(ref, "is_bumped", False)))
        and not ring.steel_cage
        and ladder is None
        and (rumble is None or not rumble.active)
    )
    if wpn_allowed and ai.outside_ring and not getattr(ai, "has_chair", False) and not getattr(ai, "weapon_kind", "") and ai.can_act():
        w_info = _nearest_ringside_weapon(ai, ring)
        if w_info is not None and w_info[2] <= 290.0:
            wx, wy, wdist = w_info
            if wdist <= 82.0 and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.55 * cd_scale
                return AIDecision(btn="X")
            mx, my = _steer_toward(wx - ai.x, wy - ai.y, 12.0, 10.0)
            return AIDecision(move_x=mx, move_y=my)

    # Cowardly Heel Bail-Out breather on the floor before re-entering (never risks count-out!)
    if ai.outside_ring and not target.outside_ring:
        ro_cnt = int(getattr(match, "ringout_count", 0))
        if ai.ai_bailout_stall_t > 0.0 and ro_cnt < 6 and ai.stamina < 72.0:
            if ai.can_act() and ai.ai_attack_cooldown <= 0.0 and _r.random() < dt * 0.65:
                ai.ai_attack_cooldown = 1.3
                return AIDecision(btn="TAUNT")
            return AIDecision()
        if hasattr(ring, "nearest_apron_side_outside") and ring.nearest_apron_side_outside(ai.x, ai.y) is None:
            from sim_style import CENTER_X, CENTER_Y
            mx, my = _steer_toward(CENTER_X - ai.x, CENTER_Y - ai.y, 8.0, 8.0)
            return AIDecision(move_x=mx, move_y=my)
        if ai.can_act() and ai.ai_attack_cooldown <= 0.0:
            ai.ai_attack_cooldown = 0.85
            return AIDecision(btn="RING")
    elif not ai.outside_ring and target.outside_ring:
        # In count-out matches, if the count is already late (>= limit - 5), stay inside to win by count-out!
        ro_cnt = int(getattr(match, "ringout_count", 0))
        ro_lim = int(getattr(match, "ringout_limit", 20))
        if not (getattr(getattr(match, "rules", None), "countout_enabled", False) and ro_cnt >= max(4, ro_lim - 5)):
            if hasattr(ring, "nearest_rope_side_inside") and ring.nearest_rope_side_inside(ai.x, ai.y) is None:
                # Walk toward the rope side closest to the opponent at ringside
                mx, my = _steer_toward(target.x - ai.x, target.y - ai.y, 8.0, 8.0)
                return AIDecision(move_x=mx, move_y=my)
            if ai.can_act() and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.85
                return AIDecision(btn="RING")
    elif ai.outside_ring and target.outside_ring:
        # If both are outside and count-out is almost up, rush back to the apron and slide in!
        ro_cnt = int(getattr(match, "ringout_count", 0))
        ro_lim = int(getattr(match, "ringout_limit", 20))
        if getattr(getattr(match, "rules", None), "countout_enabled", False) and ro_cnt >= max(6, ro_lim - 4):
            if hasattr(ring, "nearest_apron_side_outside") and ring.nearest_apron_side_outside(ai.x, ai.y) is None:
                from sim_style import CENTER_X, CENTER_Y
                mx, my = _steer_toward(CENTER_X - ai.x, CENTER_Y - ai.y, 8.0, 8.0)
                return AIDecision(move_x=mx, move_y=my)
            if ai.can_act() and ai.ai_attack_cooldown <= 0.0:
                ai.ai_attack_cooldown = 0.85
                return AIDecision(btn="RING")
        # Navigate cleanly around the ring apron corners if the ring lies directly between AI and target
        if hasattr(ring, "nearest_apron_side_outside"):
            from sim_style import APRON_HALF, CENTER_X, CENTER_Y
            wall = APRON_HALF + 26.0
            mid_x, mid_y = (ai.x + target.x) * 0.5, (ai.y + target.y) * 0.5
            if abs(mid_x - CENTER_X) < wall and abs(mid_y - CENTER_Y) < wall and math.hypot(target.x - ai.x, target.y - ai.y) > 130.0:
                c_off = APRON_HALF + 64.0
                corners_out = (
                    (CENTER_X - c_off, CENTER_Y - c_off),
                    (CENTER_X + c_off, CENTER_Y - c_off),
                    (CENTER_X + c_off, CENTER_Y + c_off),
                    (CENTER_X - c_off, CENTER_Y + c_off),
                )
                cx, cy = min(
                    corners_out,
                    key=lambda c: math.hypot(c[0] - ai.x, c[1] - ai.y) + math.hypot(target.x - c[0], target.y - c[1]),
                )
                mx, my = _steer_toward(cx - ai.x, cy - ai.y, 10.0, 10.0)
                return AIDecision(move_x=mx, move_y=my)

    # Smart Top-Rope Dive check: confirm target is downed/stunned & in range instead of diving blindly!
    if ai.state == "top_rope":
        tdist = math.hypot(target.x - ai.x, target.y - ai.y)
        if ai.state_time >= 0.34 and target.state in ("down", "dizzy", "corner_stun", "hit") and tdist <= 460.0:
            return AIDecision(btn="A")
        if ai.state_time >= 0.90:
            return AIDecision(btn="A" if (tdist <= 340.0 and target.state != "block") else "Y")
        return AIDecision()

    if ai.state == "rope_rebound":
        dx, dy = target.x - ai.x, target.y - ai.y
        if _near(ai, dx, dy, 132.0, 42.0):
            # Super-heavyweights smash with running A/B body blocks; highflyers favor B dropkicks!
            b_prob = 0.35 if wc == "super_heavy" else (0.65 if style_s == "highflyer" else 0.52)
            return AIDecision(btn="B" if _r.random() < b_prob else "A")
        if getattr(ai, "free_facing", False):
            if getattr(ai, "whipped_run", False):
                return AIDecision()
            mx, my = _steer_toward(dx, dy, 18.0, 14.0)
            return AIDecision(move_x=mx, move_y=my)
        _, my = _steer_toward(0.0, dy, 18.0, 14.0)
        return AIDecision(move_y=my)

    if not ai.can_act() or ai.state == "rope_run":
        return AIDecision()

    dx = target.x - ai.x
    dy = target.y - ai.y
    dist = math.hypot(dx, dy)
    match_dmg = max(ai.damage, target.damage)
    act_phase = 1 if match_dmg < 33.0 else (2 if match_dmg < 72.0 else 3)
    if action_director is not None:
        act_phase = max(act_phase, int(action_director.pacing.act))
    act_cd_mult = cd_scale * (0.88 if act_phase == 3 else 1.0)

    # ---- 7. MEASURABLE REACTION DELAY DEFENSE (ZERO FRAME-1 SUPERHUMAN PARRIES!) ----
    threat_active = (
        target.state in ("punch", "kick", "dive")
        and dist < 138.0
        and (ai.free_facing or abs(dy) < 42.0)
    )
    if threat_active:
        ai.ai_threat_seen_t += dt
        if ai.ai_threat_seen_t >= prof.reaction_delay_s:
            style_mult = (
                1.15 if style_s in ("technical", "dirty_tech")
                else (1.08 if style_s == "striker" else (0.78 if style_s in ("brawler", "powerhouse") else 1.0))
            )
            spam_bonus = 0.20 if (len(target.recent_attacks) >= 3 and len(set(target.recent_attacks[-3:])) == 1) else 0.0
            # Fair timed counter-reversal attempt scaled by difficulty + TEC rating + anti-spam!
            if action_director is not None:
                from ratings import ratings_of
                tec_bonus = max(-0.06, min(0.14, (ratings_of(ai).tec - 80) / 140.0))
                base_rev = float(getattr(ai, "diff_rev_prob", 0.14 if difficulty == "NORMAL" else (0.28 if difficulty == "HARD" else (0.42 if difficulty == "LEGEND" else 0.05))))
                p_rev = min(0.72, max(0.0, base_rev + tec_bonus + spam_bonus))
                if _r.random() < p_rev * (dt * 12.0):
                    if action_director.reversals.open_window(ai, has_threat=True):
                        ai.ai_threat_seen_t = 0.0
                        return AIDecision(blocking=True)
            p_guard = min(0.80, prof.guard_prob * style_mult + spam_bonus)
            if _r.random() < p_guard * (dt * 10.0):
                ai.ai_threat_seen_t = 0.0
                ai.ai_block_timer = _r.uniform(0.18, 0.32)
                return AIDecision(blocking=True)
    else:
        ai.ai_threat_seen_t = 0.0

    # ---- 8. SIGNATURE FINISHER ----
    # WRC7.4 pacing: the finisher is the end of a build. It waits for a worn opponent (40+ damage),
    # unless the match is long or the meter has sat full a while, and a press that didn't land
    # isn't repeated for 2.5 s (the CPU re-pressed every 0.85 s while out of position).
    ai.__dict__.setdefault("fin_press_cd", 0.0)
    ai.fin_press_cd = max(0.0, ai.fin_press_cd - dt)
    if ai.momentum >= 100.0:
        ai.fin_full_t = ai.__dict__.get("fin_full_t", 0.0) + dt
    else:
        ai.fin_full_t = 0.0
    worn = (float(getattr(target, "damage", 0.0)) >= 40.0
            or float(getattr(match, "match_elapsed", 0.0) or 0.0) >= 120.0
            or ai.fin_full_t >= 20.0)
    if (ai.momentum >= 100.0 and worn and ai.fin_press_cd <= 0.0 and dist <= 140.0
            and (ai.free_facing or abs(dy) <= 46.0) and ai.ai_attack_cooldown <= 0.0):
        ai.ai_attack_cooldown = 0.85 * act_cd_mult
        ai.ai_pressure_count = 0
        ai.fin_press_cd = 2.5
        return AIDecision(btn="FIN")

    # ---- 8b. COWARDLY HEEL BAIL-OUT WHEN HURT & GASSED ----
    if (
        align == "heel"
        and not is_surging
        and not ai.outside_ring
        and not ring.steel_cage
        and not ring.tag_team
        and ladder is None
        and (rumble is None or not rumble.active)
        and ai.damage >= 56.0
        and ai.stamina < 42.0
        and target.is_standing()
        and dist < 150.0
        and ai.ai_bailout_cd <= 0.0
        and ai.ai_attack_cooldown <= 0.0
        and _r.random() < dt * 0.55
    ):
        ai.ai_bailout_cd = 18.0
        ai.ai_bailout_stall_t = 2.1
        ai.ai_attack_cooldown = 0.9
        ai._heel_bailout_pending = True
        return AIDecision(btn="RING")

    # ---- 9. GROUNDED TARGET INTERACTIONS ----
    if target.state == "down":
        # Sprint 2: Weight-class gated turnbuckle climbs! Super-heavyweights NEVER climb top ropes randomly!
        if wc == "super_heavy":
            climb_p = 0.0
        elif style_s == "highflyer" or trait == "highflyer_ace":
            climb_p = 0.48
        else:
            climb_p = 0.18
        if climb_p > 0.0 and not ai.outside_ring and target.damage >= 35.0 and ai.ai_attack_cooldown <= 0.0 and ring.nearest_corner(ai.x, ai.y) is not None and _r.random() < climb_p:
            ai.ai_attack_cooldown = 1.25 * act_cd_mult
            return AIDecision(btn="Y", stick_x=1.0 if dx > 0 else -1.0)

        # No DQ / Bumped-Ref weapon run-out when foe is down in Act 2/3!
        if (
            wpn_allowed
            and not ai.outside_ring
            and not getattr(ai, "has_chair", False)
            and not getattr(ai, "weapon_kind", "")
            and target.damage >= 55.0
            and ai.ai_weapon_fetch_cd <= 0.0
            and ai.ai_attack_cooldown <= 0.0
            and _nearest_ringside_weapon(ai, ring) is not None
            and _r.random() < (0.20 if is_heel_or_dirty else 0.11)
        ):
            ai.ai_weapon_fetch_cd = 12.0
            ai.ai_attack_cooldown = 0.85
            return AIDecision(btn="RING")

        # Act 2/3 signature taunt when foe is down (especially to top off Finisher momentum or draw Heel heat!)
        taunt_p = 0.068 if (is_heel_or_dirty and ai.damage < target.damage) else (0.055 if (82.0 <= ai.momentum < 100.0) else 0.024)
        if dist > 110.0 and ai.momentum < 98.0 and ai.ai_attack_cooldown <= 0.0 and _r.random() < taunt_p:
            ai.ai_attack_cooldown = 1.35
            return AIDecision(btn="TAUNT")

        if ai.free_facing and target.state == "down" and not getattr(target, "ring_zone", "ring").startswith("apron"):
            import sim_ai
            return sim_ai.ground_decision(ai, target, match, _r)
        if ai.near_downed(target) and ai.ai_attack_cooldown <= 0.0:
            r = _r.random()
            can_win_pin = (
                not ai.outside_ring
                and (rumble is None or not rumble.active)
                and ladder is None
                and (target.damage >= 74.0 or target.finisher_stun_timer > 0.0)
                and (not ring.tag_team or (ai.is_legal and target.is_legal))
            )
            if can_win_pin and r < (0.64 if act_phase == 3 else 0.54):
                ai.ai_attack_cooldown = 0.90 * act_cd_mult
                # Heels cheat with Feet-on-Ropes / Pulling-Tights Dirty Pins!
                use_dirty_pin = (
                    is_heel_or_dirty
                    and (ref_blind or ring.is_near_ropes(target.x, target.y))
                    and _r.random() < (0.72 if ref_blind else 0.35)
                )
                return AIDecision(btn="X", stick_y=1.0 if use_dirty_pin else 0.0)
            # Heels exploit blind/bumped ref (or No DQ) with Downed Dirty Chokehold!
            if is_heel_or_dirty and (ref_blind or not dq_enabled) and r < 0.28:
                ai.ai_attack_cooldown = 0.95 * act_cd_mult
                return AIDecision(btn="X", stick_y=1.0)
            if r < 0.24:
                ai.ai_attack_cooldown = 0.85 * act_cd_mult
                return AIDecision(btn="B")
            if r < 0.44:
                # Technical legends prefer Knee Drop (works the legs!); others mix Elbow & Knee Drop!
                ai.ai_attack_cooldown = 1.05 * act_cd_mult
                knee_p = 0.72 if style_s in ("technical", "dirty_tech") else 0.45
                return AIDecision(btn="B", stick_x=1.0) if _r.random() < knee_p else AIDecision(btn="Y")
            if r < 0.70:
                ai.ai_attack_cooldown = 1.20 * act_cd_mult
                return AIDecision(btn="A")
            ai.ai_attack_cooldown = 0.72 * act_cd_mult
            return AIDecision(move_x=(-0.65 if dx > 0 else 0.65))
        if dist > 62.0:
            mx, my = _steer_toward(dx, dy, 16.0, 12.0)
            return AIDecision(move_x=mx, move_y=my)
        return AIDecision()

    if target.state == "fall":
        return AIDecision()

    # ---- 10. NEUTRAL BREATHER / BACKPEDAL RESET (WATCHES OPPONENT WHILE STEPPING BACK!) ----
    if ai.ai_breather_timer > 0.0 and not is_surging and stalemate < 0.4 and target.state != "dizzy":
        if ai.free_facing and dist > 1e-4:
            ux, uy = dx / dist, dy / dist
            side = 1.0 if int(getattr(ai, "team_id", 0)) % 2 == 0 else -1.0
            sx, sy = -uy * side, ux * side
            rad = -0.68 if dist < 145.0 else (-0.15 if dist < 185.0 else 0.0)
            mx_b = ux * rad + sx * 0.45
            my_b = uy * rad + sy * 0.45
            bm = math.hypot(mx_b, my_b) or 1.0
            return AIDecision(move_x=mx_b / bm * 0.75, move_y=my_b / bm * 0.75)
        back_x = -0.55 if (dist < 105.0 and dx > 0) else (0.55 if (dist < 105.0 and dx < 0) else 0.0)
        _, my = _steer_toward(0.0, dy, 18.0, 16.0)
        return AIDecision(move_x=back_x, move_y=my * 0.5)

    # ---- 10b. CONTEXTUAL IRISH-WHIP REBOUND DROPKICK OPPORTUNITY (BOUNDED AI TIMING) ----
    if (
        ai.ai_attack_cooldown <= 0.0
        and hasattr(ai, "can_whip_rebound_dropkick")
        and ai.can_whip_rebound_dropkick(target)
        and 65.0 <= dist <= 185.0
        and _r.random() < dt * 2.6
    ):
        _face(ai, dx, dy)
        ai.ai_attack_cooldown = 0.75 * act_cd_mult
        return AIDecision(btn="B")

    # ---- 11. STANDING OFFENSE (3-ACT PACING + ARCHETYPE PERSONALITIES + WEAPON SWINGS!) ----
    is_brawl = len(enemies) >= 2
    grapple_bias = (
        0.48 if style_s == "technical" else (
            0.40 if style_s == "dirty_tech" else (
                0.34 if style_s == "powerhouse" else (
                    0.16 if style_s == "striker" else (
                        0.20 if style_s == "brawler" else (
                            0.26 if style_s == "highflyer" else 0.30
                        )
                    )
                )
            )
        )
    )
    if act_phase == 1 and style_s in ("technical", "allrounder"):
        grapple_bias = min(0.56, grapple_bias + 0.04)
    if arch == "technician":
        grapple_bias = min(0.75, grapple_bias + 0.06)
    elif arch == "showstopper":
        grapple_bias = max(0.14, grapple_bias - 0.05)
    if is_brawl:
        grapple_bias = max(0.14, grapple_bias - 0.09)
    has_wpn = bool(getattr(ai, "has_chair", False) or getattr(ai, "weapon_kind", ""))
    if has_wpn:
        grapple_bias = 0.0  # Swing the weapon instead of dropping into lockup!
    elif ai.free_facing:
        grapple_bias = min(0.85, grapple_bias + 0.35)   # 3D sim style: the lock-up is the core of the match

    strike_reach_ai = 126.0 if (is_brawl or has_wpn) else 116.0
    if ai.ai_attack_cooldown <= 0.0 and _near(ai, dx, dy, strike_reach_ai, 36.0):
        _face(ai, dx, dy)
        if not is_surging:
            ai.ai_pressure_count += 1
            if ai.ai_pressure_count >= prof.max_pressure_burst:
                ai.ai_pressure_count = 0
                ai.ai_breather_timer = prof.breather_s * (0.60 if is_brawl else 1.0)
        if has_wpn:
            ai.ai_attack_cooldown = 0.52 * act_cd_mult
            return AIDecision(btn="A")
        roll = _r.random()
        if roll < grapple_bias:
            ai.ai_attack_cooldown = 0.85 * act_cd_mult
            return AIDecision(btn="X")
        rem = max(1e-4, 1.0 - grapple_bias)
        punch_share = 0.50 if style_s == "powerhouse" else (0.68 if style_s == "striker" else (0.72 if style_s == "brawler" else 0.64))
        if roll < grapple_bias + rem * punch_share:
            ai.ai_attack_cooldown = (0.34 if style_s == "striker" else (0.36 if is_brawl else 0.42)) * act_cd_mult
            return AIDecision(btn="A")
        ai.ai_attack_cooldown = (0.48 if style_s == "striker" else (0.50 if is_brawl else 0.58)) * act_cd_mult
        return AIDecision(btn="B")

    # Occasional rope run from long distance (higher for Highflyers & Showstoppers, lower for super-heavy!)
    run_p = 0.008 if wc == "super_heavy" else (0.028 if style_s == "highflyer" else (0.024 if style_s == "striker" else (0.022 if is_brawl else 0.014)))
    if arch == "showstopper":
        run_p *= 1.35
    elif stalemate >= 0.45:
        run_p *= 1.45
    if ai.ai_attack_cooldown <= 0.0 and not ai.outside_ring and dist > 240.0 and _r.random() < run_p:
        ai.ai_attack_cooldown = 1.6 * act_cd_mult
        return AIDecision(btn="Y", stick_x=1.0 if dx > 0 else -1.0)

    # ---- 12. SMOOTH ANTI-OSCILLATION APPROACH & FOOTWORK ----
    if ai.ai_decision_timer <= 0.0:
        ai.ai_decision_timer = _r.uniform(prof.decision_min_s, prof.decision_max_s) * (0.80 if is_brawl else 1.0)
        if dist > (96.0 if is_brawl else 106.0):
            ai.ai_goal_dx, ai.ai_goal_dy = _steer_toward(dx, dy, 22.0, 14.0)
        elif abs(dy) > 22.0 and not ai.free_facing:
            ai.ai_goal_dx = 0.0
            ai.ai_goal_dy = 1.0 if dy > 0 else -1.0
        else:
            if ai.free_facing and dist > 1e-4:
                # Calm pro-wrestling circling/backpedal spacing between exchanges (never stiff stationary freeze!)
                ux, uy = dx / dist, dy / dist
                side = getattr(ai, "sim_circle_side", 1.0 if int(getattr(ai, "team_id", 0)) % 2 == 0 else -1.0)
                sx, sy = -uy * side, ux * side
                rad = -0.55 if dist < 96.0 else 0.12
                mx_f, my_f = sx * 0.65 + ux * rad, sy * 0.65 + uy * rad
                fm = math.hypot(mx_f, my_f) or 1.0
                ai.ai_goal_dx, ai.ai_goal_dy = mx_f / fm * 0.72, my_f / fm * 0.72
            else:
                # Calm footsie spacing step (zero high-frequency flip-flop!)
                ai.ai_goal_dx = 0.0 if dist >= 72.0 else (-0.45 if dx > 0 else 0.45)
                ai.ai_goal_dy = 0.0

    return AIDecision(move_x=ai.ai_goal_dx, move_y=ai.ai_goal_dy)
