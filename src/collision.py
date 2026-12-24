"""Phase 2: Unified Order-Invariant 2.5D Pushbox Solver, Pair-Specific Contact Lock-Up Tracking,
Continuous Swept Running Collisions & Symmetric Simultaneous Strike Contact Resolution!"""

from __future__ import annotations

from dataclasses import dataclass
import math

from animator import FloatingCallout
from combat_rules import resolve_shoulder_block_clash
from collision_shapes import (
    Box3D,
    can_push_collide,
    get_collision_layer,
    get_hurtbox,
    get_pushbox,
    swept_box3d_overlap,
)


def compute_body_metrics(height_cm: float, power_mult: float) -> tuple[float, float, float]:
    """Return tight, physical (body_rx, body_ry, mass) scaled to each Legend's build (Genesis-inspired contact!)."""
    h_n = max(0.0, min(1.2, (height_cm - 180.0) / 28.0))
    p_n = max(0.0, min(1.2, (power_mult - 0.96) / 0.34))
    body_rx = 21.0 + 4.0 * h_n + 9.5 * p_n  # ~21.5px (Owen/HBK) .. ~33.5px (Yokozuna/Earthquake)
    body_ry = 10.5 + 2.2 * p_n              # ~10.5px .. ~13.0px tight depth band (clean front/back brush-past!)
    mass = 1.0 + 0.35 * h_n + 0.85 * p_n    # 1.0 .. 2.15 relative mass
    return body_rx, body_ry, mass


def actor_sort_key(w) -> tuple:
    """Stable canonical identity key independent of list iteration order."""
    return (getattr(w, "roster_id", ""), getattr(w, "slot", ""), getattr(w, "team_id", 0), id(w))


def canonical_pair_key(wa, wb) -> tuple[int, int]:
    """Unordered stable key for a pair of wrestlers."""
    ia, ib = id(wa), id(wb)
    return (ia, ib) if ia <= ib else (ib, ia)


def canonical_tie_sign(wa, wb) -> float:
    """Deterministic +1/-1 separation sign for exact equal-position overlap, invariant under [wa, wb] reversal!"""
    return 1.0 if actor_sort_key(wa) < actor_sort_key(wb) else -1.0


class PairContactTracker:
    """Pair-specific contact timer ownership (Phase 2 fix for shared single-actor lockup timer!).

    Tracks contact duration strictly per unordered wrestler pair, automatically clearing whenever
    that pair separates, changes eligibility/zone, becomes busy, or either actor leaves play.
    """

    def __init__(self, threshold: float = 0.18) -> None:
        self.threshold = float(threshold)
        self.timers: dict[tuple[int, int], float] = {}

    def reset(self) -> None:
        self.timers.clear()

    def clear_actor(self, actor) -> None:
        aid = id(actor)
        dead = [k for k in self.timers if aid in k]
        for k in dead:
            self.timers.pop(k, None)

    def get_timer(self, wa, wb) -> float:
        return self.timers.get(canonical_pair_key(wa, wb), 0.0)

    def update_pairs(self, eligible_pairs: set[tuple[int, int]], dt: float) -> set[tuple[int, int]]:
        """Advance timers for currently touching eligible pairs, purge all others, return triggered pairs."""
        # Remove any pair that separated, changed state/zone, or became ineligible!
        for k in list(self.timers.keys()):
            if k not in eligible_pairs:
                del self.timers[k]

        triggered: set[tuple[int, int]] = set()
        for k in eligible_pairs:
            t = self.timers.get(k, 0.0) + dt
            if t >= self.threshold:
                del self.timers[k]
                triggered.add(k)
            else:
                self.timers[k] = t
        return triggered


def resolve_axis_separated_contact(
    ax: float,
    ay: float,
    bx: float,
    by: float,
    rx: float,
    ry: float,
    inv_ma: float,
    inv_mb: float,
    stiffness: float = 0.92,
    tie_sign: float = 1.0,
) -> tuple[float, float, float, float, bool]:
    """Axis-Separated Body Contact Solver (X-only side-by-side / Y-only front-back brush-past!).
    Uses canonical `tie_sign` when dx == 0 & dy == 0 so reversed actor ordering yields identical separation!"""
    total_inv = inv_ma + inv_mb
    if total_inv <= 1e-6 or rx <= 1.0 or ry <= 1.0:
        return 0.0, 0.0, 0.0, 0.0, False
    dx = bx - ax
    dy = by - ay
    adx = abs(dx)
    ady = abs(dy)
    if adx >= rx or ady >= ry:
        return 0.0, 0.0, 0.0, 0.0, False

    pen_x = rx - adx
    pen_y = ry - ady
    wa = inv_ma / total_inv
    wb = inv_mb / total_inv

    # Prefer X separation when aligned shoulder-to-shoulder; resolve Y only when stepping past front/back!
    if (pen_x / rx) <= (pen_y / ry) * 1.18:
        sx = tie_sign if adx <= 1e-6 else (1.0 if dx > 0.0 else -1.0)
        px = sx * pen_x * stiffness
        return -px * wa, 0.0, px * wb, 0.0, True
    sy = tie_sign if ady <= 1e-6 else (1.0 if dy > 0.0 else -1.0)
    py = sy * pen_y * stiffness
    return 0.0, -py * wa, 0.0, py * wb, True


def resolve_ellipse_overlap(
    ax: float,
    ay: float,
    bx: float,
    by: float,
    rx: float,
    ry: float,
    inv_ma: float,
    inv_mb: float,
    stiffness: float = 1.0,
    tie_sign: float = 1.0,
) -> tuple[float, float, float, float, bool]:
    """Resolve 2D elliptical overlap between A and B weighted by inverse mass. Returns (dax, day, dbx, dby, collided)."""
    total_inv = inv_ma + inv_mb
    if total_inv <= 1e-6 or rx <= 1.0 or ry <= 1.0:
        return 0.0, 0.0, 0.0, 0.0, False
    dx = bx - ax
    dy = by - ay
    nx = dx / rx
    ny = dy / ry
    dist_sq = nx * nx + ny * ny
    if dist_sq >= 1.0:
        return 0.0, 0.0, 0.0, 0.0, False

    if dist_sq < 1e-5:
        ux, uy = tie_sign, 0.0
        pen = 1.0
    else:
        d = math.sqrt(dist_sq)
        ux, uy = nx / d, ny / d
        pen = 1.0 - d

    push_x = ux * pen * rx * stiffness
    push_y = uy * pen * ry * stiffness
    wa = inv_ma / total_inv
    wb = inv_mb / total_inv
    return -push_x * wa, -push_y * wa, push_x * wb, push_y * wb, True


def clamp_interaction_anchor(
    anchor_x: float,
    anchor_y: float,
    dx_a: float,
    dx_b: float,
    pad_a: float,
    pad_b: float,
    ring,
    outside_ring: bool,
) -> tuple[float, float, str]:
    """Clamp an interaction's anchor so NEITHER wrestler clips past ropes or Steel Cage walls!
    Returns (clamped_ax, clamped_ay, hit_wall_side)."""
    hit_wall = ""
    if outside_ring:
        min_x, max_x, min_y, max_y = ring.ringside_bounds()
    else:
        min_y = ring.min_y + 4.0
        max_y = ring.max_y - 4.0
        if anchor_y < min_y:
            anchor_y = min_y
            hit_wall = "top"
        elif anchor_y > max_y:
            anchor_y = max_y
            hit_wall = "bottom"
        min_x, max_x = ring.bounds_at_y(anchor_y)

    if outside_ring:
        anchor_y = max(min_y, min(max_y, anchor_y))

    left_ext = min(dx_a - pad_a * 0.45, dx_b - pad_b * 0.45)
    right_ext = max(dx_a + pad_a * 0.45, dx_b + pad_b * 0.45)

    lo_ax = min_x - left_ext
    hi_ax = max_x - right_ext
    if lo_ax > hi_ax:
        anchor_x = (min_x + max_x) * 0.5
    elif anchor_x < lo_ax:
        anchor_x = lo_ax
        hit_wall = "left"
    elif anchor_x > hi_ax:
        anchor_x = hi_ax
        hit_wall = "right"

    return anchor_x, anchor_y, hit_wall


def check_throw_domino_hits(
    thrower,
    victim,
    wrestlers: list,
    match,
    ring,
    sfx,
    sparks: list,
    waves: list,
    dusts: list,
    crowd_fx,
    callouts: list[FloatingCallout],
    fx_factory,
) -> int:
    """When a thrown/slammed victim crashes down in a multi-man brawl, bowl over nearby bystanders!"""
    hits = 0
    for w in sorted(wrestlers, key=actor_sort_key):
        if w is thrower or w is victim or w.role != "active" or w.outside_ring != victim.outside_ring:
            continue
        if match.is_busy(w) or not w.is_standing():
            continue
        dx = w.x - victim.x
        dy = w.y - victim.y
        if abs(dx) <= (w.body_rx + victim.body_rx + 18.0) and abs(dy) <= (w.body_ry + victim.body_ry + 12.0):
            push = canonical_tie_sign(victim, w) if abs(dx) <= 1e-5 else (1.0 if dx > 0 else -1.0)
            w.damage = min(100.0, w.damage + w.sim_dmg_scale * (4.5))
            w.hit_flash = 0.14
            w.since_hit_timer = 0.0
            w.start_state("fall")
            w.vx = push * 265.0
            w.vy = 55.0 if dy >= 0 else -55.0
            w.vz = 235.0
            fx_factory(sparks, waves, dusts, w.x, w.y, heavy=False)
            callouts.append(FloatingCallout("DOMINO CRASH!!", w.x, w.y - 118.0, (255, 198, 72)))
            sfx.play("mat", x=w.x)
            crowd_fx.trigger_pop(0.65)
            hits += 1
    return hits


def _clamp_actor_zone(w, ring) -> None:
    """Constrain any free active actor to their legal zone without clipping walls or apron."""
    if w.state in ("cage_climb", "cage_top", "ladder_climb", "ladder_top", "top_rope", "ring_cross"):
        return
    if w.state == "rope_brace" and getattr(w, "free_facing", False) and getattr(w, "rope_contact_pos", None) is not None:
        return                                       # 3D: sunk into the ropes (Wrestler.update owns the position)
    if w.outside_ring:
        w.x, w.y = ring.clamp_ringside(w.x, w.y)
    elif getattr(w, "ring_zone", "ring") in ("apron_l", "apron_r"):
        w.y = max(ring.min_y + 12.0, min(ring.max_y - 12.0, w.y))
        w.x = ring.apron_x_at_y(w.ring_zone, w.y)
    else:
        w.y = max(ring.min_y, min(ring.max_y, w.y))
        lo_x, hi_x = ring.bounds_at_y(w.y)
        w.x = max(lo_x, min(hi_x, w.x))


def resolve_all_collisions(
    wrestlers: list,
    match,
    rumble_elims: list,
    ring,
    ref,
    ladder,
    sfx,
    sparks: list,
    waves: list,
    dusts: list,
    crowd_fx,
    callouts: list[FloatingCallout],
    dt: float,
    allow_auto_lockup: bool,
    fx_factory,
    spark_cls,
    pair_tracker: PairContactTracker | None = None,
) -> tuple[float, float]:
    """Unified Order-Invariant 2.5D Collision Solver (Phase 2):
      1. Continuous swept running collisions (head-on Double Collision / Shoulder Bounce — zero tunneling!)
      2. 3-pass Jacobi-accumulated pushbox separation (standing vs standing, free vs shells, downed, ladder)
         — mathematically invariant under reversed/permuted `wrestlers` order!
      3. Pair-specific contact tracking (`PairContactTracker`) for walk-in Collar-and-Elbow auto-lockup
      4. Ring & ringside boundary clamping after each pass (zero corner/wall deadlock or jitter!)
      5. Swept Referee Bump detection + soft avoidance
    Returns (shake_t, shake_mag)."""
    shake_t, shake_mag = 0.0, 0.0
    ordered = sorted(wrestlers, key=actor_sort_key)

    # -------------------------------------------------------------------------
    # 1. CONTINUOUS SWEPT RUNNING COLLISIONS (collected BEFORE mutating states!)
    # -------------------------------------------------------------------------
    if not match.is_victory:
        run_events: list[tuple[float, tuple, str, object, object]] = []
        for i in range(len(ordered)):
            wa = ordered[i]
            if get_collision_layer(wa, match) != "running" or wa.run_bump_cd > 0.0:
                continue
            pa0 = get_pushbox(wa, (getattr(wa, "prev_x", wa.x), getattr(wa, "prev_y", wa.y), getattr(wa, "prev_z", wa.z)))
            pa1 = get_pushbox(wa)
            for j in range(len(ordered)):
                if i == j:
                    continue
                wb = ordered[j]
                if wb.role != "active" or wb.outside_ring != wa.outside_ring or match.is_busy(wb):
                    continue
                lb = get_collision_layer(wb, match)
                if lb not in ("running", "free_standing"):
                    continue
                if lb == "running" and j < i:
                    continue  # Handle symmetric head-on pair once in canonical order
                pb0 = get_pushbox(wb, (getattr(wb, "prev_x", wb.x), getattr(wb, "prev_y", wb.y), getattr(wb, "prev_z", wb.z)))
                pb1 = get_pushbox(wb)
                hit, toi = swept_box3d_overlap(pa0, pa1, pb0, pb1)
                if not hit:
                    continue
                if lb == "running" and wb.run_bump_cd <= 0.0:
                    run_events.append((toi, (actor_sort_key(wa), actor_sort_key(wb)), "double", wa, wb))
                elif lb == "free_standing" and wb.team_id != wa.team_id:
                    rdir = 1.0 if wa.vx >= 0.0 else -1.0
                    # Runner moving toward defender (either at start or end of tick)
                    if (wb.x - getattr(wa, "prev_x", wa.x)) * rdir >= -12.0:
                        run_events.append((toi, (actor_sort_key(wa), actor_sort_key(wb)), "bump", wa, wb))

        run_events.sort(key=lambda e: (e[0], e[1]))
        handled_runners: set[int] = set()
        for _, _, kind, wa, wb in run_events:
            if id(wa) in handled_runners or id(wb) in handled_runners:
                continue
            if kind == "double":
                handled_runners.add(id(wa))
                handled_runners.add(id(wb))
                dx_ab = wb.x - wa.x
                sign = canonical_tie_sign(wa, wb) if abs(dx_ab) <= 1e-5 else (1.0 if dx_ab > 0.0 else -1.0)
                mid_x, mid_y = (wa.x + wb.x) * 0.5, (wa.y + wb.y) * 0.5
                clash = resolve_shoulder_block_clash(
                    getattr(wa, "weight_class", "heavy"),
                    getattr(wb, "weight_class", "heavy"),
                    atk_power=getattr(wa, "power_mult", 1.0),
                    def_power=getattr(wb, "power_mult", 1.0),
                    defender_running=True,
                )
                if clash == "attacker_wins":
                    wa.run_bump_cd = 0.55
                    wa.hit_reaction_variant = "armor_recoil"
                    wa.add_momentum(5.0)
                    sh_dmg = (5.0 * 1.15 if getattr(wa, "weight_class", "heavy") == "super_heavy" else 3.4) * getattr(wa, "power_mult", 1.0)
                    wb.damage = min(100.0, wb.damage + wb.sim_dmg_scale * (sh_dmg))
                    if hasattr(wb, "apply_limb_wear"):
                        wb.apply_limb_wear("torso", 4.5)
                    wb.hit_flash = 0.14
                    wb.run_bump_cd = 0.65
                    wb.start_state("fall")
                    wb.hit_reaction_variant = "shblock_rebound"
                    wb.vx = sign * 305.0
                    wb.vy = 0.0
                    wb.vz = 250.0
                    fx_factory(sparks, waves, dusts, mid_x, mid_y, heavy=True)
                    callouts.append(FloatingCallout("SHOULDER BLOCK!!", mid_x, mid_y - 122.0, (255, 224, 72)))
                    sfx.play("shoulder_bump", x=mid_x)
                    sfx.play("lockup", x=mid_x)
                    crowd_fx.trigger_pop(0.65)
                    shake_t, shake_mag = max(shake_t, 0.14), max(shake_mag, 7.5)
                elif clash == "defender_armor_wins":
                    wb.run_bump_cd = 0.55
                    wb.hit_reaction_variant = "armor_recoil"
                    wb.add_momentum(5.0)
                    sh_dmg = (5.0 * 1.15 if getattr(wb, "weight_class", "heavy") == "super_heavy" else 3.4) * getattr(wb, "power_mult", 1.0)
                    wa.damage = min(100.0, wa.damage + wa.sim_dmg_scale * (sh_dmg))
                    if hasattr(wa, "apply_limb_wear"):
                        wa.apply_limb_wear("torso", 4.5)
                    wa.hit_flash = 0.14
                    wa.run_bump_cd = 0.65
                    wa.start_state("fall")
                    wa.hit_reaction_variant = "shblock_rebound"
                    wa.vx = -sign * 305.0
                    wa.vy = 0.0
                    wa.vz = 250.0
                    fx_factory(sparks, waves, dusts, mid_x, mid_y, heavy=True)
                    callouts.append(FloatingCallout("BOUNCED OFF!!", mid_x, mid_y - 122.0, (124, 212, 255)))
                    sfx.play("shoulder_bump", x=mid_x)
                    sfx.play("lockup", x=mid_x)
                    crowd_fx.trigger_pop(0.65)
                    shake_t, shake_mag = max(shake_t, 0.14), max(shake_mag, 7.5)
                else:
                    for w_col, dir_s in ((wa, -sign), (wb, sign)):
                        w_col.damage = min(100.0, w_col.damage + w_col.sim_dmg_scale * (4.0))
                        if hasattr(w_col, "apply_limb_wear"):
                            w_col.apply_limb_wear("torso", 4.5)
                        w_col.hit_flash = 0.14
                        w_col.run_bump_cd = 0.65
                        w_col.start_state("fall")
                        w_col.hit_reaction_variant = "shblock_chest"
                        w_col.vx = dir_s * 265.0
                        w_col.vy = 0.0
                        w_col.vz = 235.0
                    fx_factory(sparks, waves, dusts, mid_x, mid_y, heavy=True)
                    callouts.append(FloatingCallout("DOUBLE COLLISION!!", mid_x, mid_y - 122.0, (255, 224, 72)))
                    sfx.play("slam_heavy", x=mid_x)
                    sfx.play("crowd_ooh")
                    crowd_fx.trigger_pop(0.85)
                    shake_t, shake_mag = max(shake_t, 0.18), max(shake_mag, 9.0)
            else:
                handled_runners.add(id(wa))
                rdir = 1.0 if wa.vx >= 0.0 else -1.0
                wa.run_bump_cd = 0.55
                mid_x, mid_y = (wa.x + wb.x) * 0.5, (wa.y + wb.y) * 0.5
                bump_res = resolve_shoulder_block_clash(
                    getattr(wa, "weight_class", "heavy"),
                    getattr(wb, "weight_class", "heavy"),
                    atk_power=getattr(wa, "power_mult", 1.0),
                    def_power=getattr(wb, "power_mult", 1.0),
                    defender_running=False,
                    defender_blocking=(wb.state == "block"),
                )
                if bump_res == "defender_armor_wins" or (wb.mass >= wa.mass + 0.30):
                    wa.start_state("hit")
                    wa.hit_reaction_variant = "shblock_rebound"
                    wb.hit_reaction_variant = "armor_recoil"
                    wa.vx = -rdir * 230.0
                    wa.damage = min(100.0, wa.damage + wa.sim_dmg_scale * (1.5))
                    sparks.append(spark_cls(mid_x, mid_y - 68.0, heavy=False, guard=True))
                    callouts.append(FloatingCallout("BOUNCED OFF!", mid_x, mid_y - 118.0, (124, 212, 255)))
                    sfx.play("shoulder_bump", x=mid_x)
                    sfx.play("guard_block", x=mid_x)
                    shake_t, shake_mag = max(shake_t, 0.08), max(shake_mag, 4.5)
                else:
                    sh_dmg = (5.0 * 1.15 if getattr(wa, "weight_class", "heavy") == "super_heavy" else 3.4) * getattr(wa, "power_mult", 1.0)
                    wb.vx += rdir * 210.0 * (wa.mass / max(0.8, wb.mass))
                    wb.damage = min(100.0, wb.damage + wb.sim_dmg_scale * (sh_dmg))
                    if hasattr(wb, "apply_limb_wear"):
                        wb.apply_limb_wear("torso", 4.5)
                    wa.add_momentum(5.0)
                    wb.hit_flash = 0.08
                    if wb.state in ("idle", "walk"):
                        wb.start_state("hit")
                        wb.hit_reaction_variant = "shblock_chest"
                    sparks.append(spark_cls(mid_x, mid_y - 68.0, heavy=False))
                    callouts.append(FloatingCallout("SHOULDER BLOCK!", mid_x, mid_y - 116.0, (255, 228, 112)))
                    sfx.play("shoulder_bump", x=mid_x)
                    sfx.play("lockup", x=mid_x)
                    shake_t, shake_mag = max(shake_t, 0.09), max(shake_mag, 5.0)

    # -------------------------------------------------------------------------
    # 2. BUILD EXPLICIT SOLID EXCLUSION SHELLS FOR BUSY INTERACTIONS
    # -------------------------------------------------------------------------
    shells: list[tuple[float, float, float, float, bool, set]] = []
    for it in match.interactions:
        if it.done:
            continue
        parts = set(it.participants())
        if not parts:
            continue
        is_out = all(w.outside_ring for w in parts)
        srx = 64.0 if it.kind == "grapple" else 54.0
        sry = 24.0
        shells.append((it.anchor_x, it.anchor_y, srx, sry, is_out, parts))
    for el in rumble_elims:
        if el.done:
            continue
        shells.append((el.anchor_x, el.anchor_y, 56.0, 24.0, False, {el.attacker, el.victim}))

    # -------------------------------------------------------------------------
    # 3. THREE-PASS ORDER-INVARIANT JACOBI PUSHBOX SEPARATION + PAIR LOCK-UP
    # -------------------------------------------------------------------------
    eligible_lockup_pairs: set[tuple[int, int]] = set()
    pair_objs: dict[tuple[int, int], tuple] = {}

    for pass_idx in range(3):
        disp: dict[int, list[float]] = {id(w): [0.0, 0.0] for w in ordered}
        layers: dict[int, str] = {id(w): get_collision_layer(w, match) for w in ordered}
        for w in ordered:                            # WRC45: the ropes are between them and everybody else (3D)
            if w.state == "ring_cross" or (w.role == "apron" and getattr(w, "free_facing", False)):
                layers[id(w)] = "none"
        stiff_main = 0.82 if pass_idx < 2 else 0.90

        # 3a. Free Standing vs Free Standing (Axis-Separated Contact)
        for i in range(len(ordered)):
            wa = ordered[i]
            la = layers[id(wa)]
            for j in range(i + 1, len(ordered)):
                wb = ordered[j]
                lb = layers[id(wb)]
                if not can_push_collide(la, lb):
                    continue
                if wa.outside_ring != wb.outside_ring:
                    continue
                if getattr(wa, "ring_zone", "ring") != getattr(wb, "ring_zone", "ring"):
                    continue
                rx = wa.body_rx + wb.body_rx
                ry = wa.body_ry + wb.body_ry
                tsign = canonical_tie_sign(wa, wb)
                dax, day, dbx, dby, hit = resolve_axis_separated_contact(
                    wa.x, wa.y, wb.x, wb.y, rx, ry, 1.0 / wa.mass, 1.0 / wb.mass, stiffness=stiff_main, tie_sign=tsign
                )
                if hit:
                    disp[id(wa)][0] += dax
                    disp[id(wa)][1] += day
                    disp[id(wb)][0] += dbx
                    disp[id(wb)][1] += dby
                # Pair-specific contact eligibility for snappy WrestleFest-style walk-in Collar-and-Elbow auto-lockup!
                # Begins tracking during final forward step-in (rx + 26px) so lockup snaps cleanly on arrival without chest-grind!
                if (
                    pass_idx == 0
                    and allow_auto_lockup
                    and wa.team_id != wb.team_id
                    and wa.wakeup_guard <= 0.0
                    and wb.wakeup_guard <= 0.0
                    and abs(wa.y - wb.y) <= ry * 0.90
                    and (wa.state == "walk" or wb.state == "walk")
                ):
                    dx_pair = wb.x - wa.x
                    adx_pair = abs(dx_pair)
                    closing_in = (
                        (wa.state == "walk" and wa.vx * dx_pair > 25.0)
                        or (wb.state == "walk" and wb.vx * (-dx_pair) > 25.0)
                    )
                    if hit or (adx_pair <= rx + 26.0 and closing_in):
                        pk = canonical_pair_key(wa, wb)
                        eligible_lockup_pairs.add(pk)
                        pair_objs[pk] = (wa, wb)

        # 3b. Free Standing Wrestlers vs Solid Ongoing Interaction Shells
        for w in ordered:
            if layers[id(w)] != "free_standing":
                continue
            for sx, sy, srx, sry, is_out, parts in shells:
                if w in parts or w.outside_ring != is_out:
                    continue
                dax, day, _, _, hit = resolve_ellipse_overlap(
                    w.x, w.y, sx, sy, w.body_rx + srx * 0.72, w.body_ry + sry * 0.78, 1.0, 0.0, stiffness=0.80
                )
                if hit:
                    disp[id(w)][0] += dax
                    disp[id(w)][1] += day

        # 3c. Downed Body De-Stacking & Gentle Skirt-Around for Walkers
        for i in range(len(ordered)):
            wa = ordered[i]
            if layers[id(wa)] != "downed":
                continue
            for j in range(i + 1, len(ordered)):
                wb = ordered[j]
                if layers[id(wb)] != "downed" or wb.outside_ring != wa.outside_ring:
                    continue
                dax, day, dbx, dby, hit = resolve_ellipse_overlap(
                    wa.x, wa.y, wb.x, wb.y, 48.0, 18.0, 1.0, 1.0, stiffness=0.50, tie_sign=canonical_tie_sign(wa, wb)
                )
                if hit:
                    disp[id(wa)][0] += dax
                    disp[id(wa)][1] += day
                    disp[id(wb)][0] += dbx
                    disp[id(wb)][1] += dby
            for wb in ordered:
                if wb is wa or layers[id(wb)] != "free_standing" or wb.outside_ring != wa.outside_ring:
                    continue
                if wb.state in ("idle", "walk"):
                    _, _, dbx, dby, hit = resolve_ellipse_overlap(
                        wa.x, wa.y, wb.x, wb.y, 34.0, 14.0, 0.0, 1.0, stiffness=0.42, tie_sign=canonical_tie_sign(wa, wb)
                    )
                    if hit:
                        disp[id(wb)][0] += dbx
                        disp[id(wb)][1] += dby

        # 3d. Solid Standing Ladder Base Deflection
        if ladder is not None and ladder.state == "standing":
            for w in ordered:
                if layers[id(w)] != "free_standing" or w.outside_ring:
                    continue
                if w.state in ("idle", "walk", "block") and w is not ladder.climber_left and w is not ladder.climber_right:
                    dax, day, _, _, hit = resolve_ellipse_overlap(
                        w.x, w.y, ladder.x, ladder.y, w.body_rx + 22.0, w.body_ry + 10.0, 1.0, 0.0, stiffness=0.72
                    )
                    if hit:
                        disp[id(w)][0] += dax
                        disp[id(w)][1] += day

        # Apply accumulated Jacobi displacements symmetrically & re-clamp to legal ring/ringside bounds!
        for w in ordered:
            dx_tot, dy_tot = disp[id(w)]
            if dx_tot != 0.0 or dy_tot != 0.0:
                w.x += dx_tot
                w.y += dy_tot
            if w.role == "active" and not match.is_busy(w):
                _clamp_actor_zone(w, ring)

    # -------------------------------------------------------------------------
    # 4. PAIR-SPECIFIC AUTO-LOCKUP RESOLUTION (OWNED PER PAIR, NOT SHARED!)
    # -------------------------------------------------------------------------
    if pair_tracker is not None:
        if allow_auto_lockup and not match.is_victory:
            triggered_pairs = pair_tracker.update_pairs(eligible_lockup_pairs, dt)
            for pk in sorted(triggered_pairs):
                wa, wb = pair_objs[pk]
                if match.is_busy(wa) or match.is_busy(wb):
                    continue
                if wa.state == "walk" and wb.state != "walk":
                    init_w, oth_w = wa, wb
                elif wb.state == "walk" and wa.state != "walk":
                    init_w, oth_w = wb, wa
                else:
                    init_w, oth_w = (wa, wb) if actor_sort_key(wa) < actor_sort_key(wb) else (wb, wa)
                bias = 0.55 if oth_w.state == "dizzy" else 0.14
                if match.try_grapple(init_w, oth_w, sfx, bias=bias):
                    pair_tracker.clear_actor(init_w)
                    pair_tracker.clear_actor(oth_w)
        else:
            pair_tracker.reset()

    # -------------------------------------------------------------------------
    # 5. SWEPT REFEREE BUMP DETECTION + SOFT AVOIDANCE
    # -------------------------------------------------------------------------
    if ref is not None and not match.is_victory and ref.state != "victory":
        if not ref.is_bumped:
            ref_b0 = Box3D(getattr(ref, "prev_x", ref.x) - 22.0, getattr(ref, "prev_x", ref.x) + 22.0,
                           getattr(ref, "prev_y", ref.y) - 14.0, getattr(ref, "prev_y", ref.y) + 14.0, 0.0, 80.0, kind="ref")
            ref_b1 = Box3D(ref.x - 22.0, ref.x + 22.0, ref.y - 14.0, ref.y + 14.0, 0.0, 80.0, kind="ref")
            for w in ordered:
                if w.role != "active" or w.outside_ring:
                    continue
                if w.state in ("fall", "dive") and math.hypot(w.vx, w.vy) >= 160.0:
                    wb0 = get_hurtbox(w, (getattr(w, "prev_x", w.x), getattr(w, "prev_y", w.y), getattr(w, "prev_z", w.z)))
                    wb1 = get_hurtbox(w)
                    hit_ref, _ = swept_box3d_overlap(wb0, wb1, ref_b0, ref_b1)
                    if hit_ref:
                        push_dir = 1.0 if ref.x >= w.x else -1.0
                        ref.trigger_bump(push_dir)
                        sparks.append(spark_cls((w.x + ref.x) * 0.5, ref.y - 54.0, heavy=True))
                        callouts.append(FloatingCallout("REF BUMP!!", ref.x, ref.y - 110.0, (255, 118, 92)))
                        sfx.play("ref_bump", x=ref.x)
                        sfx.play("crowd_ooh")
                        crowd_fx.trigger_pop(0.75)
                        shake_t, shake_mag = max(shake_t, 0.14), max(shake_mag, 6.5)
                        break

        if not ref.is_bumped and ref.state not in ("slap_down", "slap_up", "kneel"):
            rdx, rdy = 0.0, 0.0
            for w in ordered:
                if w.role != "active" or w.outside_ring:
                    continue
                dax, day, _, _, hit = resolve_ellipse_overlap(
                    ref.x, ref.y, w.x, w.y, 24.0 + w.body_rx, 14.0 + w.body_ry, 1.0, 0.0, stiffness=0.55
                )
                if hit:
                    rdx += dax
                    rdy += day
            ref.x += rdx
            ref.y += rdy
            ref.y = max(ring.min_y + 6.0, min(ring.max_y - 6.0, ref.y))
            lo_x, hi_x = ring.bounds_at_y(ref.y)
            ref.x = max(lo_x + 12.0, min(hi_x - 12.0, ref.x))

    return shake_t, shake_mag


# =============================================================================
#  6. SIMULTANEOUS CONTACT COLLECTION & SYMMETRIC TIE-RULE RESOLVER
# =============================================================================

@dataclass(frozen=True)
class StrikeCandidate:
    attacker: object
    defender: object
    hit_kind: str       # "strike", "stomp", "breakup"
    heavy: bool
    is_sweep: bool
    toi: float          # Earliest continuous time-of-impact in [0.0, 1.0]
    dist: float         # Center-to-center distance at impact
    priority: int       # 3=Weapon/Dive, 2=Running, 1=Heavy Stand, 0=Light Stand


def collect_and_filter_strikes(wrestlers: list, match, allow_busy_breakup: bool) -> tuple[list[StrikeCandidate], set[tuple[int, int]]]:
    """Collect ALL strike/stomp/breakup contact candidates BEFORE mutating any actor state!

    Enforces:
      - Exact continuous swept CCD across [prev_pos -> cur_pos] & active frame interval.
      - Single-hit moves pick ONLY the earliest/closest valid target; sweep moves hit all distinct targets once.
      - Symmetric mutual exchange rules (eliminating P1 array-order bias!):
          * Strictly earlier TOI (delta > 0.05) wins.
          * Strictly higher move priority wins (e.g., Running Clothesline > Standing Jab).
          * Equal TOI & equal priority -> MUTUAL TRADE (both hits apply symmetrically!).
    Returns (accepted_candidates_in_canonical_order, mutual_trade_pair_keys)."""
    ordered = sorted(wrestlers, key=actor_sort_key)
    raw_by_attacker: dict[int, list[StrikeCandidate]] = {}

    for attacker in ordered:
        if attacker.role != "active" or match.is_busy(attacker):
            continue
        cands: list[StrikeCandidate] = []
        for defender in ordered:
            if defender is attacker or defender.role != "active" or defender.team_id == attacker.team_id:
                continue
            hk, heavy, is_sweep, toi, prio = attacker.query_attack_contact(
                defender, allow_busy_breakup=allow_busy_breakup
            )
            if hk:
                dist = math.hypot(defender.x - attacker.x, defender.y - attacker.y)
                cands.append(StrikeCandidate(attacker, defender, hk, heavy, is_sweep, toi, dist, prio))
        if cands:
            cands.sort(key=lambda c: (c.toi, c.dist, actor_sort_key(c.defender)))
            # Single-hit moves strictly select 1 target; sweeping moves keep all unique targets
            raw_by_attacker[id(attacker)] = cands if cands[0].is_sweep else [cands[0]]

    # Flatten into lookup by directed pair (id(attacker), id(defender))
    all_cands: list[StrikeCandidate] = [c for clist in raw_by_attacker.values() for c in clist]
    by_dir: dict[tuple[int, int], StrikeCandidate] = {(id(c.attacker), id(c.defender)): c for c in all_cands}

    suppressed: set[tuple[int, int]] = set()
    mutual_trades: set[tuple[int, int]] = set()
    for (aid, did), c_ab in by_dir.items():
        if (did, aid) in by_dir and aid < did:
            c_ba = by_dir[(did, aid)]
            if c_ab.hit_kind == "strike" and c_ba.hit_kind == "strike":
                toi_diff = c_ab.toi - c_ba.toi
                if toi_diff < -0.05:
                    suppressed.add((did, aid))
                elif toi_diff > 0.05:
                    suppressed.add((aid, did))
                elif c_ab.priority > c_ba.priority:
                    suppressed.add((did, aid))
                elif c_ba.priority > c_ab.priority:
                    suppressed.add((aid, did))
                else:
                    # Exact symmetric trade: BOTH land cleanly!
                    mutual_trades.add(canonical_pair_key(c_ab.attacker, c_ab.defender))

    accepted = [
        c for c in all_cands
        if (id(c.attacker), id(c.defender)) not in suppressed
    ]
    accepted.sort(key=lambda c: (c.toi, actor_sort_key(c.attacker), actor_sort_key(c.defender)))
    return accepted, mutual_trades
