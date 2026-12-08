"""3D Exhibition Match Types:
  1. Last Man Standing  ("LAST MAN STANDING" / key "lms")
  2. Falls Count Anywhere ("FALLS COUNT ANYWHERE" / key "fca")
  3. Tables Match       ("TABLES MATCH" / key "tables")

All match state, counts, table placement, break attribution, and victory conditions
are strictly simulation-owned and deterministic at 60 Hz.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. LAST MAN STANDING
# ---------------------------------------------------------------------------
LMS_COUNT_LIMIT: int = 10
LMS_COUNT_RATE: float = 1.0          # 1 referee count per second while downed
LMS_STANDING_STATES = frozenset({"idle", "walk", "run", "block", "punch", "kick", "taunt", "rope_run", "rope_rebound"})
LMS_PAUSED_REF_STATES = frozenset({"down", "fall", "hit", "dizzy"})
# A 3D knockdown lasts about 4 s even at full damage, so a 10-count could never be reached (found by
# tools/match_harness.py, WRC2.4). In Last Man Standing a beaten man stays down longer: up to
# LMS_DOWN_EXTRA_MAX more seconds, scaled by damage above LMS_DOWN_EXTRA_FROM, plus a finisher bonus.
# Mashing (up to 35% of the knockdown) still saves anyone short of full damage.
LMS_DOWN_EXTRA_FROM: float = 50.0
LMS_DOWN_EXTRA_MAX: float = 12.0
LMS_DOWN_FINISHER_BONUS: float = 3.0


def lms_down_extra(damage: float, finisher_stunned: bool) -> float:
    """Extra knockdown seconds a wrestler gets in Last Man Standing."""
    frac = max(0.0, min(1.0, (float(damage) - LMS_DOWN_EXTRA_FROM) / (100.0 - LMS_DOWN_EXTRA_FROM)))
    return LMS_DOWN_EXTRA_MAX * frac + (LMS_DOWN_FINISHER_BONUS if finisher_stunned else 0.0)


class LastManStandingController:
    """Independent 10-count controller for Last Man Standing (No DQ, no pins, no subs, no count-outs)."""

    def __init__(self) -> None:
        self.counts: Dict[int, float] = {}      # id(wrestler) -> elapsed count seconds (0.0 .. 10.0)
        self.last_int: Dict[int, int] = {}      # id(wrestler) -> last integer count announced
        self.paused_by_ref: bool = False
        self.is_draw: bool = False
        self.down_target: Dict[int, float] = {}  # id(wrestler) -> knockdown length for the current fall

    def configure_rules(self, sim) -> None:
        sim.rules.win_pin = False
        sim.rules.win_sub = False
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
        sim.match.rules = sim.rules
        self.counts.clear()
        self.last_int.clear()
        self.paused_by_ref = False
        self.is_draw = False
        self.down_target.clear()

    def count_for(self, w) -> int:
        return min(LMS_COUNT_LIMIT, int(math.floor(self.counts.get(id(w), 0.0))))

    def progress_for(self, w) -> float:
        return max(0.0, min(float(LMS_COUNT_LIMIT), self.counts.get(id(w), 0.0)))

    def step(self, sim, dt: float, sfx) -> None:
        if getattr(sim.match, "is_victory", False):
            return
        ref = getattr(sim, "ref", None)
        ref_down = ref is not None and str(getattr(ref, "state", "idle")) in LMS_PAUSED_REF_STATES
        self.paused_by_ref = ref_down
        if ref_down:
            return

        active = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][:2]
        if len(active) < 2:
            return

        ten_reached = []
        for w in active:
            wid = id(w)
            st = str(getattr(w, "state", "idle"))
            busy = sim.match.is_busy(w)
            if st == "down":
                if wid not in self.down_target:      # a new knockdown: a beaten man stays down longer
                    self.down_target[wid] = float(getattr(w, "down_duration", 0.0)) + lms_down_extra(
                        getattr(w, "damage", 0.0), float(getattr(w, "finisher_stun_timer", 0.0)) > 0.0)
                w.down_duration = max(float(getattr(w, "down_duration", 0.0)), self.down_target[wid])
            elif st != "getup":
                self.down_target.pop(wid, None)
            if st == "down" and not busy:
                # Keep downed wrestler on mat long enough for late-match drama to reach 10 when heavily beaten
                prev = self.counts.get(wid, 0.0)
                nxt = prev + dt * LMS_COUNT_RATE
                self.counts[wid] = nxt
                cur_int = min(LMS_COUNT_LIMIT, int(math.floor(nxt)))
                if cur_int > self.last_int.get(wid, 0):
                    self.last_int[wid] = cur_int
                    try:
                        sfx.play("ref_count" if cur_int < 10 else "bell", x=w.x)
                    except Exception:
                        pass
                if nxt >= float(LMS_COUNT_LIMIT):
                    ten_reached.append(w)
            elif st == "getup":
                # Actively rising pauses the count so a wrestler standing up at 9 isn't unfairly counted out
                self.counts.setdefault(wid, 0.0)
            elif st in LMS_STANDING_STATES or busy:
                # Cleanly returned to a valid standing state (or engaged in active interaction): break count!
                self.counts[wid] = 0.0
                self.last_int[wid] = 0

        if not ten_reached:
            return

        if len(ten_reached) >= 2:
            # Documented simultaneous-ten draw!
            self.is_draw = True
            sim.match.finalize_victory(
                None, None,
                "DOUBLE 10-COUNT DRAW!! NEITHER MAN ANSWERED!",
                sim.wrestlers, sfx,
                elapsed=float(getattr(sim, "match_elapsed", 0.0)),
                reason="lms_draw",
            )
            return

        loser = ten_reached[0]
        winner = active[1] if active[0] is loser else active[0]
        sim.match.finalize_victory(
            winner, loser,
            f"LAST MAN STANDING!! {winner.name} WINS BY 10-COUNT!",
            sim.wrestlers, sfx,
            elapsed=float(getattr(sim, "match_elapsed", 0.0)),
            reason="last_man_standing",
        )


# ---------------------------------------------------------------------------
# 2. FALLS COUNT ANYWHERE
# ---------------------------------------------------------------------------
class FallsCountAnywhereController:
    """Pins & submissions legal in ring OR ringside zones; No DQ, no count-outs, no outside rope break."""

    def configure_rules(self, sim) -> None:
        sim.rules.win_pin = True
        sim.rules.win_sub = True
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
        sim.match.rules = sim.rules
        sim.match.ringout_count = 0
        sim.match.ringout_timer = 0.0

    def step(self, sim, dt: float, sfx) -> None:
        # Ensure ring-out count stays disabled and referee tracks outside-ring pins/submissions
        sim.match.ringout_count = 0
        sim.match.ringout_timer = 0.0
        ref = getattr(sim, "ref", None)
        pin_or_sub = sim.match.active_pin_or_sub() if hasattr(sim.match, "active_pin_or_sub") else None
        if ref is not None and pin_or_sub is not None and getattr(pin_or_sub, "victim", None) is not None:
            vic = pin_or_sub.victim
            if getattr(vic, "outside_ring", False):
                # Move referee swiftly to the outside-ring cover so counts remain visible!
                dx = vic.x - ref.x
                dy = (vic.y - 36.0) - ref.y
                d = math.hypot(dx, dy)
                if d > 18.0:
                    step_d = min(d, 260.0 * dt)
                    ref.x += dx / d * step_d
                    ref.y += dy / d * step_d


# ---------------------------------------------------------------------------
# 3. TABLES MATCH (3D Table Prop + Qualifying Break Attribution)
# ---------------------------------------------------------------------------
TABLE_HALF_X_PX: float = 48.0        # ~35 in half-length in sim px (PX_PER_IN = 2.75)
TABLE_HALF_Y_PX: float = 28.0        # ~20 in half-width in sim px
TABLE_PICKUP_DIST_PX: float = 82.0
TABLE_PLACE_OFFSET_PX: float = 68.0
TABLE_RESPAWN_DELAY_S: float = 1.6
TABLE_THROW_PAD_PX: float = 26.0     # a thrown man breaks the table if he lands this close to its edge


@dataclass(frozen=True)
class TableBreakEvent:
    """Single authoritative break event proving table, victim, attacker & qualifying cause."""
    event_id: int
    table_id: int
    victim_id: int
    attacker_id: Optional[int]
    cause: str          # "throw" | "dive" | "heavy_fall" | "self_break"
    qualifying: bool
    pos: Tuple[float, float]


@dataclass
class TableProp:
    table_id: int
    x: float
    y: float
    yaw: float = 0.0                  # radians in sim space (0 = aligned along X)
    state: str = "standing"           # "standing" | "carried" | "broken"
    carrier: object | None = None
    broken_t: float = 0.0
    outside_ring: bool = False


class TablesMatchController:
    """Tables Match rules & 3D table prop manager (No DQ, no pins, no subs; qualifying break wins)."""

    def __init__(self) -> None:
        self.tables: List[TableProp] = []
        self.last_break: Optional[TableBreakEvent] = None
        self._event_seq: int = 0
        self._next_table_id: int = 1
        self._respawn_timer: float = 0.0
        self._seen_throw_ids: set[int] = set()

    def configure_rules(self, sim) -> None:
        from sim_style import CENTER_X, CENTER_Y
        sim.rules.win_pin = False
        sim.rules.win_sub = False
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
        sim.match.rules = sim.rules
        self.tables = [
            TableProp(table_id=1, x=CENTER_X + 125.0, y=CENTER_Y - 105.0, yaw=0.0, state="standing")
        ]
        self._next_table_id = 2
        self.last_break = None
        self._respawn_timer = 0.0
        self._seen_throw_ids.clear()
        sim.match.tables_ctrl = self          # the CPU's Tables plan reads the props through the match

    def nearest_to(self, actor, max_d: float = TABLE_PICKUP_DIST_PX) -> Optional[TableProp]:
        """The nearest standing table within reach of actor, or None. The RING button routing calls this:
        it was missing, so pressing RING in a Tables match without a table in hand raised AttributeError."""
        best, best_d = None, float(max_d)
        for tb in self.standing_tables():
            d = math.hypot(tb.x - actor.x, tb.y - actor.y)
            if d <= best_d:
                best, best_d = tb, d
        return best

    def standing_tables(self) -> List[TableProp]:
        return [t for t in self.tables if t.state == "standing"]

    def carried_by(self, actor) -> Optional[TableProp]:
        for t in self.tables:
            if t.state == "carried" and t.carrier is actor:
                return t
        return None

    def _placement_valid(self, sim, x: float, y: float, ignore_actor=None) -> bool:
        ring = sim.ring
        min_x, max_x = ring.bounds_at_y(y)
        margin_x = TABLE_HALF_X_PX + 12.0
        margin_y = TABLE_HALF_Y_PX + 12.0
        if not (min_x + margin_x <= x <= max_x - margin_x and ring.min_y + margin_y <= y <= ring.max_y - margin_y):
            return False
        for w in sim.wrestlers:
            if w is ignore_actor or getattr(w, "role", "active") != "active" or getattr(w, "outside_ring", False):
                continue
            if abs(w.x - x) < TABLE_HALF_X_PX * 0.85 and abs(w.y - y) < TABLE_HALF_Y_PX * 0.85:
                return False
        for tb in self.tables:
            if tb.state == "standing":
                if abs(tb.x - x) < TABLE_HALF_X_PX * 1.6 and abs(tb.y - y) < TABLE_HALF_Y_PX * 1.6:
                    return False
        return True

    def try_interact(self, sim, actor, sfx) -> bool:
        """Pick up a nearby standing table OR place a carried table cleanly inside the ring."""
        if getattr(sim.match, "is_victory", False) or getattr(actor, "outside_ring", False):
            return False
        if sim.match.is_busy(actor) or not actor.can_act():
            return False

        carried = self.carried_by(actor)
        if carried is not None:
            fx, fy = actor.forward()
            px = actor.x + fx * TABLE_PLACE_OFFSET_PX
            py = actor.y + fy * TABLE_PLACE_OFFSET_PX
            if not self._placement_valid(sim, px, py, ignore_actor=actor):
                sim.match.flash_banner("NO ROOM TO SET TABLE!", 0.75)
                return False
            carried.x = px
            carried.y = py
            carried.yaw = math.atan2(fy, fx) + math.pi * 0.5
            carried.state = "standing"
            carried.carrier = None
            try:
                sfx.play("mat", x=px)
            except Exception:
                pass
            sim.match.flash_banner(f"{actor.name} SETS UP THE TABLE!", 0.85)
            return True

        # Try picking up nearest standing table
        best = None
        best_d = TABLE_PICKUP_DIST_PX
        for tb in self.standing_tables():
            d = math.hypot(tb.x - actor.x, tb.y - actor.y)
            if d <= best_d:
                best, best_d = tb, d
        if best is not None:
            best.state = "carried"
            best.carrier = actor
            try:
                sfx.play("grab", x=actor.x)
            except Exception:
                pass
            sim.match.flash_banner(f"{actor.name} CARRIES THE TABLE!", 0.75)
            return True
        return False

    def drop_if_carried(self, sim, actor) -> None:
        tb = self.carried_by(actor)
        if tb is None:
            return
        # Drop safely back to standing if space is clear, else gently clamp inside ring
        ring = sim.ring
        min_x, max_x = ring.bounds_at_y(actor.y)
        tb.x = max(min_x + TABLE_HALF_X_PX + 14.0, min(max_x - TABLE_HALF_X_PX - 14.0, actor.x))
        tb.y = max(ring.min_y + TABLE_HALF_Y_PX + 14.0, min(ring.max_y - TABLE_HALF_Y_PX - 14.0, actor.y))
        tb.state = "standing"
        tb.carrier = None

    def _point_on_table(self, tb: TableProp, x: float, y: float, pad: float = 8.0) -> bool:
        if tb.state != "standing":
            return False
        dx, dy = x - tb.x, y - tb.y
        c, s = math.cos(-tb.yaw), math.sin(-tb.yaw)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
        return abs(lx) <= (TABLE_HALF_X_PX + pad) and abs(ly) <= (TABLE_HALF_Y_PX + pad)

    def _trigger_break(self, sim, tb: TableProp, victim, attacker, cause: str, sfx) -> Optional[TableBreakEvent]:
        if tb.state != "standing" or getattr(sim.match, "is_victory", False):
            return None
        qualifying = (attacker is not None and attacker is not victim and cause in ("throw", "dive", "heavy_fall"))
        tb.state = "broken"
        tb.carrier = None
        tb.broken_t = float(getattr(sim, "match_elapsed", 0.0))
        self._event_seq += 1
        ev = TableBreakEvent(
            event_id=self._event_seq,
            table_id=tb.table_id,
            victim_id=id(victim),
            attacker_id=id(attacker) if attacker is not None else None,
            cause=cause,
            qualifying=qualifying,
            pos=(tb.x, tb.y),
        )
        self.last_break = ev
        victim.damage = min(100.0, float(victim.damage) + float(getattr(victim, "sim_dmg_scale", 1.0)) * 9.0)
        victim.since_hit_timer = 0.0
        try:
            sfx.play("slam_finisher", x=tb.x)
            sim.ring.trigger_mat_bounce(92.0)
        except Exception:
            pass
        if qualifying:
            sim.match.finalize_victory(
                attacker, victim,
                f"THROUGH THE TABLE!! {attacker.name} WINS THE TABLES MATCH!",
                sim.wrestlers, sfx,
                elapsed=float(getattr(sim, "match_elapsed", 0.0)),
                reason="tables_match",
            )
        else:
            # Self-break (missed dive or unattributed fall): table shatters, NO win, respawn fresh table!
            self._respawn_timer = TABLE_RESPAWN_DELAY_S
            sim.match.flash_banner("TABLE SHATTERED! (SELF-BREAK — NO WIN!)", 1.35)
        return ev

    def step(self, sim, dt: float, sfx) -> None:
        if getattr(sim.match, "is_victory", False):
            return

        # Keep carried tables synced to carrier & auto-drop if carrier is hit/busy
        for tb in self.tables:
            if tb.state == "carried":
                c = tb.carrier
                if c is None or str(getattr(c, "state", "")) in ("hit", "fall", "down", "dizzy") or sim.match.is_busy(c):
                    self.drop_if_carried(sim, c)
                else:
                    fx, fy = c.forward()
                    tb.x = c.x + fx * 26.0
                    tb.y = c.y + fy * 26.0
                    tb.yaw = math.atan2(fy, fx) + math.pi * 0.5

        # Respawn a fresh standing table if all tables were self-broken
        if not self.standing_tables() and not any(t.state == "carried" for t in self.tables):
            if self._respawn_timer > 0.0:
                self._respawn_timer = max(0.0, self._respawn_timer - dt)
            if self._respawn_timer <= 0.0:
                from sim_style import CENTER_X, CENTER_Y
                self.tables.append(TableProp(
                    table_id=self._next_table_id,
                    x=CENTER_X - 120.0 if (self._next_table_id % 2 == 0) else CENTER_X + 120.0,
                    y=CENTER_Y - 95.0,
                    yaw=0.0,
                    state="standing",
                ))
                self._next_table_id += 1
                sim.match.flash_banner("NEW TABLE SET UP IN THE RING!", 1.0)

        # 1. Qualifying Paired Grapple Throw impacts onto a standing table!
        for it in getattr(sim.match, "interactions", ()):
            if it.kind != "grapple" or getattr(it, "phase", "") != "throw":
                continue
            if not getattr(it, "impact_fired", False) or id(it) in self._seen_throw_ids:
                continue
            vic = getattr(it, "loser", None)
            atk = getattr(it, "winner", None)
            if vic is None or atk is None or getattr(vic, "outside_ring", False):
                continue
            for tb in list(self.standing_tables()):
                # pad: vic.x/y is one point; the body landing across the table is ~18 in deep (WRC2.4)
                if self._point_on_table(tb, vic.x, vic.y, pad=TABLE_THROW_PAD_PX):
                    self._seen_throw_ids.add(id(it))
                    self._trigger_break(sim, tb, vic, atk, "throw", sfx)
                    return

        # 2. Qualifying Airborne Dive impact OR Self-Break on missed dive!
        for w in sim.wrestlers:
            if getattr(w, "role", "active") != "active" or getattr(w, "outside_ring", False):
                continue
            st = str(getattr(w, "state", ""))
            # Missed dive landing directly on a standing table -> self-break (NO win!)
            if st == "dive" and float(getattr(w, "z", 0.0)) <= 12.0 and float(getattr(w, "vz", 0.0)) <= 0.0:
                hit_ids = set(getattr(w, "attack_hit_ids", ()) or ())
                hit_any = bool(getattr(w, "attack_has_hit", False) or hit_ids)
                for tb in list(self.standing_tables()):
                    if self._point_on_table(tb, w.x, w.y, pad=12.0):
                        if hit_any:
                            vic = next((o for o in sim.wrestlers if o is not w and (id(o) in hit_ids or self._point_on_table(tb, o.x, o.y, pad=22.0))), None)
                            if vic is not None:
                                self._trigger_break(sim, tb, vic, w, "dive", sfx)
                                return
                        self._trigger_break(sim, tb, w, None, "self_break", sfx)
                        return

            # 3. Qualifying high-impact opponent-caused fall landing onto standing table!
            if st == "fall" and float(getattr(w, "z", 0.0)) <= 16.0 and float(getattr(w, "vz", 0.0)) <= 0.0:
                speed = math.hypot(float(getattr(w, "vx", 0.0)), float(getattr(w, "vy", 0.0)))
                atk = getattr(w, "struck_by", None)
                if atk is not None and atk is not w and speed >= 130.0:
                    for tb in list(self.standing_tables()):
                        if self._point_on_table(tb, w.x, w.y, pad=10.0):
                            self._trigger_break(sim, tb, w, atk, "heavy_fall", sfx)
                            return

        # 4. Gentle physical push-out for ordinary walking wrestlers (walking into table NEVER breaks it!)
        for tb in self.standing_tables():
            for w in sim.wrestlers:
                if getattr(w, "role", "active") != "active" or getattr(w, "outside_ring", False):
                    continue
                if sim.match.is_busy(w) or str(getattr(w, "state", "")) in ("dive", "fall", "top_rope"):
                    continue
                dx, dy = w.x - tb.x, w.y - tb.y
                c, s = math.cos(-tb.yaw), math.sin(-tb.yaw)
                lx = dx * c - dy * s
                ly = dx * s + dy * c
                hx, hy = TABLE_HALF_X_PX + 10.0, TABLE_HALF_Y_PX + 10.0
                if abs(lx) < hx and abs(ly) < hy:
                    ox = hx - abs(lx)
                    oy = hy - abs(ly)
                    if ox < oy:
                        lx = hx if lx >= 0.0 else -hx
                    else:
                        ly = hy if ly >= 0.0 else -hy
                    c2, s2 = math.cos(tb.yaw), math.sin(tb.yaw)
                    w.x = tb.x + lx * c2 - ly * s2
                    w.y = tb.y + lx * s2 + ly * c2


# ---------------------------------------------------------------------------
# 4. HELL IN A CELL (Locked Ringside Steel Cell + Roof, No DQ, No Escape)
# ---------------------------------------------------------------------------
# The Cell wall, from the same measurement the renderer draws it at (arena.build_hell_in_a_cell:
# RING_HALF + 86 in), less 10 in of body. It used to be 250 x 232 px, which is inside the 330 px rope
# line, so rope runs were stopped short of the ropes and never rebounded (WRC2.4: two CPU men ran in
# place for the rest of a 30-minute match).
from render3d import ring_spec as _RS
from sim_style import PX_PER_IN as _PX_PER_IN
HIAC_HALF_X_PX: float = (_RS.RING_HALF + 86.0 - 10.0) * _PX_PER_IN   # 539 px
HIAC_HALF_Y_PX: float = HIAC_HALF_X_PX
HIAC_IMPACT_SPEED_PX: float = 115.0  # minimum speed to trigger brutal Cell-wall impact damage
HIAC_WALL_COOLDOWN_S: float = 0.75


class HellInACellController:
    """Hell in a Cell match controller:
      - Giant roofed steel Cell enclosing the ring AND ringside walkway
      - Pinfall or submission legal inside the ring or on the ringside floor inside the Cell
      - No DQ, no count-outs, NO cage escape (locked roofed Cell)
      - High-speed impacts into the outer steel Cell walls deal bonus damage, metallic clank & shake
    """

    def __init__(self) -> None:
        self._wall_cd: Dict[int, float] = {}
        self.wall_impacts: int = 0

    def configure_rules(self, sim) -> None:
        sim.rules.win_pin = True
        sim.rules.win_sub = True
        sim.rules.win_cage_escape = False
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
        sim.hell_in_a_cell = True
        sim.match.rules = sim.rules
        sim.match.ringout_count = 0
        sim.match.ringout_timer = 0.0
        self._wall_cd.clear()
        self.wall_impacts = 0

    def step(self, sim, dt: float, sfx) -> None:
        from sim_style import CENTER_X, CENTER_Y
        sim.match.ringout_count = 0
        sim.match.ringout_timer = 0.0
        if getattr(sim.match, "is_victory", False):
            return

        for wid in list(self._wall_cd):
            self._wall_cd[wid] = max(0.0, self._wall_cd[wid] - dt)
            if self._wall_cd[wid] <= 0.0:
                del self._wall_cd[wid]

        min_x = float(CENTER_X) - HIAC_HALF_X_PX
        max_x = float(CENTER_X) + HIAC_HALF_X_PX
        min_y = float(CENTER_Y) - HIAC_HALF_Y_PX
        max_y = float(CENTER_Y) + HIAC_HALF_Y_PX

        # Keep referee inside the Cell and tracking outside-ring pins/submissions
        ref = getattr(sim, "ref", None)
        pin_or_sub = sim.match.active_pin_or_sub() if hasattr(sim.match, "active_pin_or_sub") else None
        if ref is not None:
            if pin_or_sub is not None and getattr(pin_or_sub, "victim", None) is not None:
                vic = pin_or_sub.victim
                if getattr(vic, "outside_ring", False):
                    dx = vic.x - ref.x
                    dy = (vic.y - 34.0) - ref.y
                    d = math.hypot(dx, dy)
                    if d > 18.0:
                        step_d = min(d, 260.0 * dt)
                        ref.x += dx / d * step_d
                        ref.y += dy / d * step_d
            ref.x = max(min_x + 14.0, min(max_x - 14.0, float(ref.x)))
            ref.y = max(min_y + 14.0, min(max_y - 14.0, float(ref.y)))

        # Enforce locked Cell perimeter & brutal steel-wall impacts on ringside brawling
        for w in sim.wrestlers:
            if getattr(w, "role", "active") != "active":
                continue
            hit_wall = False
            nx = ny = 0.0
            if w.x < min_x:
                w.x = min_x
                hit_wall, nx = True, 1.0
            elif w.x > max_x:
                w.x = max_x
                hit_wall, nx = True, -1.0
            if w.y < min_y:
                w.y = min_y
                hit_wall, ny = True, 1.0
            elif w.y > max_y:
                w.y = max_y
                hit_wall, ny = True, -1.0
            if not hit_wall:
                continue

            vx = float(getattr(w, "vx", 0.0))
            vy = float(getattr(w, "vy", 0.0))
            speed = math.hypot(vx, vy)
            st = str(getattr(w, "state", "idle"))
            wid = id(w)
            if (speed >= HIAC_IMPACT_SPEED_PX or st in ("fall", "hit", "rope_run", "rope_rebound")) and wid not in self._wall_cd:
                self._wall_cd[wid] = HIAC_WALL_COOLDOWN_S
                self.wall_impacts += 1
                w.vx = nx * max(75.0, abs(vx) * 0.45) if nx else vx * 0.5
                w.vy = ny * max(75.0, abs(vy) * 0.45) if ny else vy * 0.5
                w.damage = min(100.0, float(w.damage) + float(getattr(w, "sim_dmg_scale", 1.0)) * 6.5)
                w.since_hit_timer = 0.0
                try:
                    sfx.play("cage_hit", x=w.x)
                except Exception:
                    try:
                        sfx.play("mat", x=w.x)
                    except Exception:
                        pass
                sim.match.flash_banner(f"{w.name} DRIVEN INTO THE CELL WALL!!", 1.05)


# ---------------------------------------------------------------------------
# Unified Mode3DManager attached to sim.mode3d
# ---------------------------------------------------------------------------
class Mode3DManager:
    """Attaches to MatchSimulation.mode3d for 3D Exhibition specialty match rules."""

    def __init__(self, mode_name: str) -> None:
        self.mode_name = str(mode_name or "SINGLES").upper()
        self.lms: Optional[LastManStandingController] = None
        self.fca: Optional[FallsCountAnywhereController] = None
        self.tables: Optional[TablesMatchController] = None
        self.hiac: Optional[HellInACellController] = None
        self.multiman = None
        if self.mode_name == "LAST MAN STANDING":
            self.lms = LastManStandingController()
        elif self.mode_name == "FALLS COUNT ANYWHERE":
            self.fca = FallsCountAnywhereController()
        elif self.mode_name == "TABLES MATCH":
            self.tables = TablesMatchController()
        elif self.mode_name == "HELL IN A CELL":
            self.hiac = HellInACellController()
        else:
            from multiman3d import MULTI_MAN_MODES, MultiManController
            if self.mode_name in MULTI_MAN_MODES:
                self.multiman = MultiManController(self.mode_name)

    @property
    def active(self) -> bool:
        return (
            self.lms is not None or self.fca is not None
            or self.tables is not None or self.hiac is not None
            or self.multiman is not None
        )

    def configure(self, sim) -> None:
        if self.lms is not None:
            self.lms.configure_rules(sim)
        elif self.fca is not None:
            self.fca.configure_rules(sim)
        elif self.tables is not None:
            self.tables.configure_rules(sim)
        elif self.hiac is not None:
            self.hiac.configure_rules(sim)
        elif self.multiman is not None:
            self.multiman.configure(sim)

    def step(self, sim, dt: float, sfx) -> None:
        if self.lms is not None:
            self.lms.step(sim, dt, sfx)
        elif self.fca is not None:
            self.fca.step(sim, dt, sfx)
        elif self.tables is not None:
            self.tables.step(sim, dt, sfx)
        elif self.hiac is not None:
            self.hiac.step(sim, dt, sfx)
        elif self.multiman is not None:
            self.multiman.step(sim, dt, sfx)


def attach_mode3d(sim) -> Mode3DManager:
    """Create, configure, and attach the appropriate Mode3DManager for sim.match_mode."""
    mgr = Mode3DManager(getattr(sim, "match_mode", "SINGLES"))
    sim.mode3d = mgr
    mgr.configure(sim)
    return mgr
