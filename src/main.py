"""Front Page Sports: Pro Wrestling — Traditional 32-Bit Arcade Multi-Wrestler Engine (PS1 Fire Pro / CPS-2 Style).

Renders the entire wrestling arena, 24 crisp 32-bit Legends (up to 6 active in the ring simultaneously!),
Referee, paired move sprites, sparks, sweat spray, dust puffs & motion trails on a unified 640x360
32-bit arcade framebuffer upscaled cleanly 2x to 1280x720!

Controls (Gamepad / Keyboard):
  Standing:
    Stick / D-Pad (WASD / Arrows) : Move (zero-bounce stride-locked 32-bit sprites)
    LT / RT (Shift / Q)           : Guard / Timed Perfect Parry (<160ms!)
    A (Z / J)                     : 3-Hit Punch/Chop Combo | Running Clothesline | Chair Bash
    B (X / K)                     : High Big Boot / Kick   | Running Flying Dropkick!
    Y (Y / Space)                 : Run the Ropes          | At Corner: Climb Top Rope -> Dive!
    X (C / G)                     : Grapple Lock-Up        | Vs Runner: Counter Back Drop | Grab Chair
    LB (E)                        : Exit / Enter Ring (ringside mats, steel chair, breakable table!)
    RB (F)                        : SIGNATURE FINISHER (at 100% Momentum!)
    R3 (T)                        : Crowd Taunt (+12% Momentum!)
    L3 (V / Tab in Multi-Man)     : Switch Target (3/4/6-Man Modes!)
  Vs. Downed Opponent (stand close):
    A (Z / J)         : Pick Up from Ground (Hair Pull-Up -> Grapple!)
    B (X / K)         : Ground Stomp | Dir+B: Leaping Knee/Elbow Drop!
    Y (Y / Space)     : Leaping Elbow Drop (RR 0x088)
    X (C / G)         : Pin Cover (Pure Timed Kick-Out 1... 2... 3!) | Down+X: Dirty Choke
  While Downed:
    Tap A/B/X/Y       : Active Wake-Up Mash | Hold Up/Down: Mat Roll Dodge (RR 0x050/0x052)
  In Grapple (Strictly Sega Genesis WWF Royal Rumble Moves):
    A : Body Slam   | Down+A : Eye Rake (Foul)  | Left/Right+A : Piledriver
    B : Suplex      | Down+B : Headbutt         | Left/Right+B : Hip Toss
    X : Back Drop   | Down+X : Chokehold (Foul) | Left/Right+X : Atomic Drop
    Y : Irish Whip (directional Left/Right; Victim tap Y early to reverse!)
"""

from __future__ import annotations

import math
import os
import random
import pygame

from ai_brain import (
    AI_DIFFICULTIES,
    decide_ai,
    get_ai_profile,
    normalize_difficulty,
)
from app_paths import get_resource_root, get_user_data_dir, install_crash_handler, resolve_save_path
from arena_atmosphere import ARENA_ATMOSPHERE_PROFILES, ArenaAtmosphereController
from career_mode import CareerHubScreen, CareerState
from commentary import CommentaryEngine
from match_action import attach_action_director
from ratings import get_ratings, momentum_charisma_mult, stamina_regen_mult, toughness_dmg_mult
from custom_legends import build_custom_anims
from depth_3d_fx import (
    MatRipple,
    compute_arena_light_params,
    compute_shadow_shear_bucket,
    get_lit_sprite_32,
    get_pose_shadow_32,
)
_SHADOW_CACHE: dict[tuple[int, int, bool], pygame.Surface] = {}
_SHIELD_CACHE: dict[int, pygame.Surface] = {}
_HELD_WEAPON_CACHE: dict[tuple[int, str, int, int], pygame.Surface] = {}


def _get_held_weapon_sprite_32(
    prop: pygame.Surface,
    facing: str,
    depth_scale: float,
    angle_deg: int = 0,
) -> pygame.Surface:
    """Return cached flipped/scaled/rotated held weapon prop sprite for 640x360 fb32."""
    sc_b = max(25, min(90, int(round(depth_scale * 50.0))))
    ang = int(angle_deg)
    key = (id(prop), facing, sc_b, ang)
    cached = _HELD_WEAPON_CACHE.get(key)
    if cached is not None:
        return cached
    if len(_HELD_WEAPON_CACHE) >= 256:
        _HELD_WEAPON_CACHE.clear()
    spr = pygame.transform.flip(prop, True, False) if facing == "L" else prop
    sc = sc_b / 50.0
    if abs(sc - 1.0) > 0.015:
        sw = max(4, int(round(spr.get_width() * sc)))
        sh = max(4, int(round(spr.get_height() * sc)))
        spr = pygame.transform.scale(spr, (sw, sh))
    if ang != 0:
        spr = pygame.transform.rotate(spr, ang)
    _HELD_WEAPON_CACHE[key] = spr
    return spr
from anim_manifest import (
    IMPACT_PRESETS,
    drain_timeline_events,
    eval_action_frame_index,
    eval_action_root_motion,
    resolve_action_manifest,
    resolve_frame_with_fallback,
)
from animator import (
    ArenaCrowdFX,
    DustPuff,
    DynamicCamera,
    FloatingCallout,
    MotionTrail,
    StrikeSmear,
    SweatDrop,
)
from collision import (
    PairContactTracker,
    canonical_pair_key,
    collect_and_filter_strikes,
    compute_body_metrics,
    resolve_all_collisions,
)
from collision_shapes import (
    can_interrupt_busy,
    check_ground_interaction_overlap,
    draw_collision_debug_32,
    get_active_strike_hitbox,
    get_collision_layer,
    get_hurtbox,
    strike_interval_info,
    swept_box3d_overlap,
)
from combat_rules import (
    BACKPEDAL_SPEED_MULT,
    FACING_LOCK_HYSTERESIS_X,
    HIT_STUN_LIGHT,
    HIT_STUN_RECOIL,
    MAX_STANDING_HIT_CHAIN,
    MAX_STOMP_EXTENSIONS,
    PUNCH_DUR_BY_STEP,
    PUNCH_RUNNING_DUR,
    ROPE_REBOUND_SPEED,
    ROPE_RUN_SPEED,
    WAKEUP_MASH_MAX_FRAC,
    WAKEUP_MASH_REDUCTION,
    WALK_ACCEL_RATE,
    WALK_SPEED_X,
    WALK_SPEED_Y,
    WALK_STOP_DAMP,
    WALK_STOP_SNAP_VEL,
    KICK_STAND_DUR,
    STOMP_DUR,
    MatchTelemetry,
    can_use_big_boot,
    can_use_dropkick,
    can_use_pack05_ground_attack,
    can_use_pack06_move,
    can_use_springboard,
    comeback_momentum_mult,
    compute_down_duration_rule,
    get_available_midmatch_submission,
    hit_stun_duration_for,
    is_heavy_lariat,
    limb_head_dizzy_mult,
    limb_speed_mult,
    limb_zone_for_move,
    resolve_top_rope_dive_variant,
    stamina_fatigue_mult,
    strike_total_duration,
    trait_comeback_banner,
    turnbuckle_perch_z,
)
from grapple_moves_v2 import PACK_V2_POSE_FALLBACKS
from hud_renderer import draw_match_hud
from broadcast_ui import build_text_plate, headline_plate, modal_box, slant_meter, text_plate
from ui_kit import THEME, display_font, draw_slant
from match_manager import MatchManager
from match_rating import MatchRatingResult, compute_match_rating
from match_rules import MatchRules
from moves import MOVE_DEFS
from props import BELT_WORLD_X, BELT_WORLD_Y, ChampionshipBelt, LadderProp
from referee import Referee
from replay_buffer import InstantReplayController
from ring import MAT_BL, MAT_TL, WrestlingRing
from sim_style import (CENTER_X as SQ_CENTER_X, CENTER_Y as SQ_CENTER_Y, CLASSIC, RINGOUT_LIMIT_SIM3D,
                       RINGOUT_STEP_SIM3D, SIM3D, SQUARE_TAG_APRON_POS,
                       SQUARE_TAG_CORNER_IN,
                       SquareRing, apply_sim_style, sim_getup_duration)
from sim_style import PX_PER_IN as SIM_PX_PER_IN
import sim_style as _SS      # tuning constants are read live: feel_profile swaps them
from sim_positions import handle_ground_action, sim_seated_window
import cage_escape
import mat_work
import ring_cross
import match_flow
import sim_ai
import sim_bodies
import sim_grapple as sim_grapple_mod
import sim_rating
import present3d
from roster import ROSTER, ROSTER_BY_ID, playable_ids
from rumble_manager import DEFAULT_RUMBLE_SIZE, RumbleManager, coerce_rumble_size
from select_screen import WrestlerSelectScreen
from settings_store import SettingsStore
from sfx import SoundBank
from sim_core import (
    FIXED_DT,
    INPUT_BUFFER_TICKS,
    POST_INTERACTION_GRACE_TICKS,
    EdgeInputQueue,
    FixedStepClock,
    InputBindings,
    SimRNGHub,
    cycle_manual_target,
    needs_post_interaction_grace,
    read_gamepad_axes_clean,
    resolve_common_target,
    state_context,
    transition_clears_buffer,
)
from sprite_32bit import (
    load_32bit_portraits,
    load_referee_32bit,
    load_single_wrestler_32bit,
)

WINDOW_W, WINDOW_H = 1280, 720
FB_W, FB_H = 640, 360  # True 32-bit arcade framebuffer -> crisp 2x integer upscale!
FPS = 60

BTN_A = 0       # Punch / Body Slam / Hair Pull / Select / Timed Kick-Out
BTN_B = 1       # Kick / Suplex / Stomp / Back
BTN_X = 2       # Grapple / Back Drop / Pin / Counter / Chair
BTN_Y = 3       # Run Ropes / Irish Whip / Climb Corner
BTN_LB = 4      # Exit / Enter Ring (in Select: toggle Grapple mode)
BTN_RB = 5      # Signature Finisher!
BTN_BACK = 6    # Return to Wrestler Select
BTN_START = 7   # Rematch
BTN_L3 = 8      # Switch Target (Multi-Man!)
BTN_R3 = 9      # Crowd Taunt (+Momentum!)

# Tag Team (2 vs 2) Apron & Corner Positions (Team 0 = Top-Left, Team 1 = Top-Right!)
TAG_APRON_POS: dict[int, tuple[float, float, str]] = {
    0: (172.0, 306.0, "R"),
    1: (1108.0, 306.0, "L"),
}
_TAG_GEOMETRY_CLASSIC: dict = {}


def set_tag_geometry(square: bool) -> None:
    """Point the tag tables at the square SIM3D ring or back at the classic coordinates (they are
    read at call time everywhere, so swapping their contents per match retargets every tag rule)."""
    if not _TAG_GEOMETRY_CLASSIC:
        _TAG_GEOMETRY_CLASSIC["apron"] = dict(TAG_APRON_POS)
        _TAG_GEOMETRY_CLASSIC["corner"] = dict(TAG_CORNER_IN)
    TAG_APRON_POS.clear()
    TAG_CORNER_IN.clear()
    if square:
        TAG_APRON_POS.update(SQUARE_TAG_APRON_POS)
        TAG_CORNER_IN.update(SQUARE_TAG_CORNER_IN)
    else:
        TAG_APRON_POS.update(_TAG_GEOMETRY_CLASSIC["apron"])
        TAG_CORNER_IN.update(_TAG_GEOMETRY_CLASSIC["corner"])


TAG_CORNER_IN: dict[int, tuple[float, float]] = {
    0: (294.0, 290.0),
    1: (986.0, 290.0),
}


class HitSpark:
    """Crisp 32-bit arcade starburst impact spark drawn onto native 640x360 framebuffer."""

    def __init__(self, x: float, y: float, heavy: bool = False, guard: bool = False) -> None:
        self.x = x
        self.y = y
        self.heavy = heavy
        self.guard = guard
        self.timer = 0.22 if heavy else 0.14
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.timer -= dt
        return self.timer > 0.0

    def draw_32(self, surf: pygame.Surface) -> None:
        p = 1.0 - (self.timer / self.max_timer)
        cx, cy = int(self.x * 0.5), int(self.y * 0.5)
        rays = 10 if self.heavy else 7
        rad = (28 if self.heavy else 16) * (0.45 + 0.55 * p)
        if self.guard:
            col_outer, col_inner = (80, 192, 248), (240, 248, 255)
        elif self.heavy:
            col_outer, col_inner = (248, 112, 32), (248, 248, 176)
        else:
            col_outer, col_inner = (248, 224, 64), (248, 248, 240)
        for i in range(rays):
            ang = i * (2.0 * math.pi / rays) + p * 0.45
            x2 = int(cx + math.cos(ang) * rad)
            y2 = int(cy + math.sin(ang) * rad)
            pygame.draw.line(surf, col_outer, (cx, cy), (x2, y2), 2)
        pygame.draw.circle(surf, col_inner, (cx, cy), max(2, int((7 if self.heavy else 4) * (1.0 - p * 0.5))))


class Shockwave:
    def __init__(self, x: float, y: float, heavy: bool = True) -> None:
        self.x = x
        self.y = y
        self.heavy = heavy
        self.timer = 0.30 if heavy else 0.18
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.timer -= dt
        return self.timer > 0.0

    def draw_32(self, surf: pygame.Surface) -> None:
        p = 1.0 - (self.timer / self.max_timer)
        rx = max(4, int((68 if self.heavy else 38) * (0.25 + 0.75 * p)))
        ry = max(2, int(rx * 0.34))
        alpha = max(0, int(224 * (1.0 - p)))
        ring_surf = pygame.Surface((rx * 2 + 4, ry * 2 + 4), pygame.SRCALPHA)
        pygame.draw.ellipse(ring_surf, (248, 244, 216, alpha), (2, 2, rx * 2, ry * 2), 2 if self.heavy else 1)
        surf.blit(ring_surf, (int(self.x * 0.5) - rx - 2, int(self.y * 0.5) - ry - 2))


def spawn_dust_burst(dusts: list[DustPuff], x: float, y: float, heavy: bool = True, fx_rng=None) -> None:
    _r = fx_rng if fx_rng is not None else random
    count = 8 if heavy else 4
    for i in range(count):
        ang = (i / count) * math.tau + _r.uniform(-0.2, 0.2)
        spd = _r.uniform(65.0, 155.0) if heavy else _r.uniform(35.0, 85.0)
        dusts.append(DustPuff(x, y, math.cos(ang) * spd, math.sin(ang) * spd * 0.32, size=12.0 if heavy else 8.0))


def spawn_sweat_burst(sweats: list[SweatDrop], x: float, y: float, dir_x: float, heavy: bool = False) -> None:
    for _ in range(9 if heavy else 5):
        sweats.append(SweatDrop(x, y, dir_x))


def spawn_slam_fx(sparks: list[HitSpark], waves: list[Shockwave], dusts: list[DustPuff], x: float, y: float, heavy: bool = True, fx_rng=None) -> None:
    sparks.append(HitSpark(x, y - 22.0, heavy=heavy))
    waves.append(Shockwave(x, y, heavy=heavy))
    spawn_dust_burst(dusts, x, y, heavy=heavy, fx_rng=fx_rng)


def draw_smear_32(sm: StrikeSmear, surf: pygame.Surface) -> None:
    p = 1.0 - (sm.timer / sm.max_timer)
    alpha = max(0, int(224 * (1.0 - p)))
    f = 1 if sm.facing == "R" else -1
    w, h = 56, 36
    tmp = pygame.Surface((w, h), pygame.SRCALPHA)
    if sm.kind == "kick":
        rect = pygame.Rect(3, 3, w - 6, h - 6)
        start_a = -0.3 if f > 0 else math.pi - 1.2
        end_a = 1.2 if f > 0 else math.pi + 0.3
        pygame.draw.arc(tmp, (*sm.color, alpha), rect, start_a, end_a, 4)
        pygame.draw.arc(tmp, (248, 248, 240, alpha), rect.inflate(-4, -4), start_a, end_a, 2)
    else:
        y_mid = h // 2
        x0 = 6 if f > 0 else w - 6
        x1 = int(x0 + f * (38 * (0.45 + 0.55 * p)))
        pygame.draw.line(tmp, (*sm.color, alpha), (x0, y_mid), (x1, y_mid), 5)
        pygame.draw.line(tmp, (248, 248, 240, alpha), (x0, y_mid), (x1, y_mid), 2)
    surf.blit(tmp, (int(sm.x * 0.5) - w // 2, int(sm.y * 0.5) - h // 2))


def draw_dust_32(ds: DustPuff, surf: pygame.Surface) -> None:
    t = ds.timer / ds.max_timer
    alpha = max(0, int(145 * t))
    r = max(2, int(ds.size * 0.5))
    tmp = pygame.Surface((r * 2 + 2, r + 2), pygame.SRCALPHA)
    pygame.draw.ellipse(tmp, (240, 232, 216, alpha), (1, 1, r * 2, r))
    surf.blit(tmp, (int(ds.x * 0.5) - r, int(ds.y * 0.5) - r // 2))


def draw_sweat_32(sw: SweatDrop, surf: pygame.Surface) -> None:
    alpha = max(0, int(235 * (sw.timer / sw.max_timer)))
    r = max(1, sw.r // 2)
    tmp = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    pygame.draw.circle(tmp, (224, 244, 255, alpha), (r + 1, r + 1), r)
    surf.blit(tmp, (int(sw.x * 0.5) - r, int(sw.y * 0.5) - r))


# WRC5.3: archetype top-rope moves (dive_variant -> launch vz, stamina cost); the 3D layer poses them
DIVE_ARCS: dict[str, tuple[float, float]] = {
    "big_splash": (240.0, 7.0), "headbutt": (250.0, 6.0), "shoulder": (250.0, 5.0), "missile": (270.0, 6.5),
    "moonsault": (320.0, 8.0), "knee": (230.0, 5.0), "axe": (240.0, 4.5), "senton": (260.0, 6.0),
}


RISE_HIT_FROM = 0.60          # WRC31.1: a rising man (3D) can be hit from this share of his get-up ...
RISE_GUARD_OPEN = 0.40        # ... and once up, as soon as his wake-up guard (0.55 s) is down to this


def can_be_struck(w) -> bool:
    """A strike reaches a man on his feet. In 3D also one nearly up: blows used to pass through him for
    the whole get-up and 0.55 s after it (more than half of all strikes in a match)."""
    if not getattr(w, "free_facing", False):
        return w.is_standing() and w.wakeup_guard <= 0.0
    if w.state == "getup":
        return w.state_time >= RISE_HIT_FROM * max(0.1, float(getattr(w, "getup_dur", 1.0) or 1.0))
    return w.is_standing() and w.wakeup_guard <= RISE_GUARD_OPEN


class Wrestler:
    """Traditional 32-Bit Sprite-Animated Wrestler supporting 2-to-6-Man Multi-Wrestler Matches."""

    # --- Facing -----------------------------------------------------------------------------
    # `facing` keeps its classic "L"/"R" string API everywhere, backed by a continuous ground-plane
    # angle (`facing_angle`, radians, 0 = +x, pi/2 = +y toward the camera). Classic matches only
    # ever hold 0 or pi, so they behave exactly as before. In the 3D sim style (`free_facing`),
    # code that re-asserts the same side keeps the free angle and a side flip mirrors it.
    free_facing: bool = False
    sim_seated: bool = False          # 3D sim style: downed wrestler sitting up (see sim_positions)
    sim_dmg_scale: float = 1.0       # 3D sim style damage pacing (sim_style.SIM3D_DAMAGE_MULT); 1.0 = classic

    @property
    def facing(self) -> str:
        return self._facing_side

    @facing.setter
    def facing(self, value: str) -> None:
        side = "L" if value == "L" else "R"
        cur = self.__dict__.get("_facing_side")
        if cur is None or not self.free_facing:
            self._facing_angle = math.pi if side == "L" else 0.0
        elif side != cur:
            a = math.pi - self._facing_angle
            self._facing_angle = (a + math.pi) % (2.0 * math.pi) - math.pi
        self._facing_side = side

    @property
    def facing_angle(self) -> float:
        return self._facing_angle

    def set_facing_angle(self, angle: float) -> None:
        """Free-facing mode: aim the body at `angle`. The L/R side follows the x component (kept
        when facing almost straight up/down the depth axis, so sprites and old code don't flicker)."""
        a = (float(angle) + math.pi) % (2.0 * math.pi) - math.pi
        self._facing_angle = a
        c = math.cos(a)
        if c > 0.05:
            self._facing_side = "R"
        elif c < -0.05:
            self._facing_side = "L"

    def forward(self) -> tuple[float, float]:
        """Unit facing vector on the ground plane. Classic: exactly (+1, 0) or (-1, 0)."""
        if not self.free_facing:
            return (1.0, 0.0) if self._facing_side == "R" else (-1.0, 0.0)
        return math.cos(self._facing_angle), math.sin(self._facing_angle)

    def _turn_toward(self, dx: float, dy: float, dt: float) -> None:
        """Free facing: rotate toward the direction (dx, dy), limited by turn_rate (0 = instant)."""
        if abs(dx) + abs(dy) < 1e-6:
            return
        goal = math.atan2(dy, dx)
        if self.turn_rate <= 0.0:
            self.set_facing_angle(goal)
            return
        diff = (goal - self._facing_angle + math.pi) % (2.0 * math.pi) - math.pi
        step = self.turn_rate * dt
        self.set_facing_angle(self._facing_angle + max(-step, min(step, diff)))

    def _root_motion(self, manifest) -> tuple[float, float]:
        """Strike step-in lunge. Classic: the manifest's x-only rule. Free facing: along forward()."""
        if not self.free_facing:
            return eval_action_root_motion(manifest, self.state_time, self.facing, self.attack_momentum,
                                           self.vx, self.vy)
        dur = max(1e-4, manifest.duration)
        p = self.state_time / dur
        if not self.attack_momentum and manifest.lunge_speed > 0.0 and manifest.lunge_lo <= p <= manifest.lunge_hi:
            fx, fy = self.forward()
            return fx * manifest.lunge_speed, fy * manifest.lunge_speed
        return self.vx * manifest.stop_damp, self.vy * manifest.stop_damp

    def face_toward(self, tx: float, ty: float, strict: bool = False) -> None:
        """Face a ground point. Classic: L/R by x with the caller's tie rule (strict: tx > x
        faces R, else tx >= x). Free facing: aim straight at it."""
        if self.free_facing:
            if abs(tx - self.x) + abs(ty - self.y) > 1e-6:
                self.set_facing_angle(math.atan2(ty - self.y, tx - self.x))
            return
        self.facing = "R" if ((tx > self.x) if strict else (tx >= self.x)) else "L"

    def __init__(
        self,
        slot: str,
        roster_id: str,
        x: float,
        y: float,
        facing: str,
        anims: dict,
        team_id: int = 0,
        control: str = "CPU",
        role: str = "active",
        rng: random.Random | None = None,
        meta_override: dict | None = None,
    ) -> None:
        _r = rng if rng is not None else random
        meta = meta_override if meta_override is not None else ROSTER_BY_ID[roster_id]
        self.slot = slot
        self.roster_id = roster_id
        self.name = meta["name"]
        self.finisher_name = meta["finisher"]
        self.finisher_type = meta["finisher_type"]
        self.ai_style = meta["ai_style"]
        self.weight_class: str = str(meta.get("weight_class", "heavy"))
        self.trait: str = str(meta.get("trait", "brawler_grit"))
        self.trait_label: str = str(meta.get("trait_label", "ALL-ROUNDER"))
        self.alignment: str = str(meta.get("alignment", "face"))
        self.alignment_label: str = str(meta.get("alignment_label", "BABYFACE"))
        self.taunt_callout: str = str(meta.get("taunt_callout", "TAUNT! +MOMENTUM"))
        self.taunt_perk: str = str(meta.get("taunt_perk", "focus"))
        self.strike_flavor: dict[str, str] = dict(meta.get("strike_flavor", {}))
        self.comeback_surge_timer: float = 0.0
        self.comeback_surge_used: bool = False
        self.dive_variant: str = ""
        self._pending_trait_callout: str = ""
        self._heel_bailout_pending: bool = False
        # Sprint 2: Lightweight 3-Zone Limb Wear (0..100)
        self.limb_head: float = 0.0
        self.limb_torso: float = 0.0
        self.limb_legs: float = 0.0
        self._limb_callout_fired: set[str] = set()
        self.color = meta["color"]
        self.speed_mult = meta["speed"]
        self.power_mult = meta["power"]
        self.ratings = get_ratings(roster_id, meta)
        self.standing_h = float(meta["height"]) / 186.0
        self.body_rx, self.body_ry, self.mass = compute_body_metrics(float(meta["height"]), float(meta["power"]))
        self.run_bump_cd = 0.0

        self.team_id = team_id
        self.control = control  # "P1", "P2", or "CPU"
        self.role = role        # "active", "apron", "entering", "eliminated"
        self.is_legal = (role == "active")
        self.hot_tag_timer = 0.0
        self.tag_cooldown = 0.0
        self.save_runin_timer = 0.0
        self.save_cooldown = 0.0
        self.save_react_timer = 0.0
        self.returning_to_apron = False
        self.target: "Wrestler | None" = None
        self.manual_target_lock: bool = False

        self.x = x
        self.y = y
        self.z = 0.0
        self.prev_x = x
        self.prev_y = y
        self.prev_z = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.facing = facing
        # Locomotion profile (classic values; the 3D sim style overrides them, see sim_style.py)
        self.walk_speed_x = WALK_SPEED_X
        self.walk_speed_y = WALK_SPEED_Y
        self.rope_speed_mult = 1.0
        self.turn_rate = 0.0                 # rad/s for free facing; 0 = instant
        self.rope_vec = (1.0, 0.0) if facing != "L" else (-1.0, 0.0)
        self.anims = anims
        self.idle_h32 = float(anims["idle"]["R"][0][0].get_height()) if (anims and "idle" in anims) else 92.0
        self.half_h32 = self.idle_h32 * 0.5
        self.outside_ring = False
        self.ring_zone: str = "ring"  # "ring", "apron_l", "apron_r", "ringside"

        self.state = "idle"
        self.state_time = 0.0
        self.prev_state_time = 0.0
        self.anim_time = 0.0
        self.anim_dist = 0.0
        self.attack_has_hit = False
        self.attack_hit_ids: set[int] = set()
        self.attack_momentum = False
        self.combo_step = 0
        self.combo_window = 0.0
        self.hits_taken_chain = 0
        self.chain_reset_timer = 0.0
        self.dizzy_meter = 0.0
        self.dizzy_timer = 0.0
        self.corner_stun_timer = 0.0
        self.corner_stun_hits = 0
        self.corner_climb_t = 0.0
        self.corner_target_z = 0.0
        self.exhaust_sweat_cd = 0.0
        self.rope_brace_timer = 0.0
        self.rope_brace_dur = 0.22
        self.rope_contact_side: str = ""
        self.rope_contact_pos: tuple[float, float] | None = None
        self.rope_in_angle: float = 0.0
        self.rope_out_angle: float = 0.0
        self.rope_pivot_delta: float = math.pi
        self.rope_contact_seq: int = 0
        self.rope_release_seq: int = 0
        self.walk_depth_dir = 0
        self.walking_backward: bool = False
        self.turn_pivot_timer: float = 0.0
        self._prev_facing: str = facing
        self._turn_dust_pending: bool = False
        self.step_dust_cd = 0.0
        self.step_sfx_dist = 0.0
        self.finisher_ready_cue = False
        self.mat_squash_timer = 0.0
        self.hit_flash = 0.0
        self.hit_stun_dur = HIT_STUN_LIGHT
        self.gut_hit = False
        self.strike_variant: str = ""          # "", "chop", "chop_corner", "lariat", "lariat_heavy"
        self.hit_reaction_variant: str = ""    # "", "chest_chop", "corner_chop", "lariat_flip", "lariat_spin"
        self.consecutive_chops_taken: int = 0
        self.ground_stomps_taken = 0
        self.wakeup_mash_saved = 0.0
        self.mat_roll = None               # WRC47 (mat_work): the roll he is in, the one he came out of
        self.mat_rolled = None
        self.mat_turns = self.mat_downs = 0
        self.mat_over_asked = False
        self.mat_rise = None               # (his way up, does he start flat)
        self.mat_rise_way = (0.0, 0.0)
        self.rise_flat = False
        self.mat_threat = None             # WRC48: the attack he has seen coming (which, will he roll, his reaction left)
        self.mat_dodged, self.mat_roll_rest = False, 0.0
        self.mat_sat = 0.0                 # seconds he has been sitting up
        self.down_roll_dir = 0.0
        self.down_roll_cd = 0.0
        self.down_roll_saved_t = 0.0

        # Royal Rumble Energy (100 - damage), Stamina, Momentum, Fighting Spirit & Weapons
        self.damage = 0.0
        self.damage_taken_mult = 1.0
        self.stamina = 100.0
        self.momentum = 0.0
        self.fighting_spirit = 1
        self.finisher_stun_timer = 0.0
        self.wakeup_guard = 0.0
        self.block_hold_time = 0.0
        self.since_hit_timer = 0.0
        self.recent_attacks: list[str] = []
        self.down_duration = 1.0
        self.down_prone = False
        self.has_chair = False
        self.weapon_kind: str = ""  # "", "chair", "kendo_stick", "bell_hammer"
        self.weapon_uses: int = 0
        self.has_ladder = False
        self.lockup_contact_timer = 0.0
        # Classic Blue Steel Cage, Ladder & Royal Rumble state
        self.cage_wall: str = ""
        self.cage_escape_prog: float = 0.0
        self.cage_out_t: float = 0.0            # WRC33: seconds since he went over the top rail
        self.cage_dive: bool = False
        self.cage_hit_event: bool = False
        self.ladder_side: str = ""
        self.ladder_hits_taken: int = 0
        self.ladder_dive: bool = False
        self.rumble_entry_no: int = 0
        self.last_attacker: "Wrestler | None" = None
        self.rumble_rope_crash_side: str = ""

        # Stepped crisp 32-bit sprite pose overrides & Phase 4 unified timeline state
        self.pose_override: str | None = None
        self.pose_angle: int = 0
        self.tug_idx: int = 7
        self.draw_offset_x: float = 0.0
        self.draw_offset_y: float = 0.0
        self.fired_action_events: set[int] = set()
        self.impact_hold_timer: float = 0.0
        self.local_hit_stop: float = 0.0
        self.last_anim_fallback_used: bool = False

        # Deterministic Tick-Based Arcade Input Buffer & Anti-Bleed Grace
        self.buf_btn: str = ""
        self.buf_sx: float = 0.0
        self.buf_sy: float = 0.0
        self.buf_timer: float = 0.0
        self.buf_ticks: int = 0
        self.buf_context: str = ""
        self.post_interaction_grace_ticks: int = 0

        self.rope_dir = 1.0
        self.ai_decision_timer = _r.uniform(0.18, 0.36)
        self.ai_goal_dx = 0.0
        self.ai_goal_dy = 0.0
        self.ai_attack_cooldown = _r.uniform(0.35, 0.70)
        self.ai_block_timer = 0.0

    def snapshot_prev(self) -> None:
        """Snapshot authoritative world position & state_time before a 60 Hz sim tick for CCD & interpolation."""
        self.prev_x = self.x
        self.prev_y = self.y
        self.prev_z = self.z
        self.prev_state_time = self.state_time

    def render_xyz(self, interp_alpha: float) -> tuple[float, float, float]:
        """Visual-only interpolated render position; snaps cleanly across teleports/tags/ring exits."""
        a = max(0.0, min(1.0, float(interp_alpha)))
        if a >= 0.999 or math.hypot(self.x - self.prev_x, self.y - self.prev_y) > 48.0:
            rx, ry, rz = self.x, self.y, self.z
        else:
            rx = self.prev_x + (self.x - self.prev_x) * a
            ry = self.prev_y + (self.y - self.prev_y) * a
            rz = self.prev_z + (self.z - self.prev_z) * a
        # Sprint 3 Multi-Step Turnbuckle Visual Ascent (smoothly climbs 22 -> perch_z while preserving exact physics z!)
        if self.state == "top_rope" and self.corner_climb_t > 0.0:
            u_cl = max(0.0, min(1.0, 1.0 - (self.corner_climb_t / 0.24)))
            rz = 22.0 + (rz - 22.0) * (u_cl * (2.0 - u_cl))
        return rx, ry, rz

    def clear_buffer(self) -> None:
        self.buf_btn = ""
        self.buf_ticks = 0
        self.buf_timer = 0.0
        self.buf_context = ""

    def queue_input(self, btn: str, sx: float, sy: float) -> None:
        if self.post_interaction_grace_ticks > 0 or state_context(self.state) in ("interaction", "locked"):
            return
        self.buf_btn = btn
        self.buf_sx = sx
        self.buf_sy = sy
        self.buf_ticks = INPUT_BUFFER_TICKS
        self.buf_timer = INPUT_BUFFER_TICKS * FIXED_DT
        self.buf_context = state_context(self.state)

    def start_state(self, new_state: str) -> None:
        old_state = self.state
        if transition_clears_buffer(old_state, new_state):
            self.clear_buffer()
        if needs_post_interaction_grace(old_state, new_state):
            self.post_interaction_grace_ticks = POST_INTERACTION_GRACE_TICKS
        self.state = new_state
        self.state_time = 0.0
        self.prev_state_time = 0.0
        # WRC47: after a throw, a pin or a missed dive he gets up from flat, not from sitting
        self.rise_flat = bool(new_state == "getup" and self.mat_sat < mat_work.SAT_UP_S)
        self.mat_sat = 0.0
        self.mat_rise = None
        if new_state != "down_roll":
            self.mat_roll = None
        if new_state not in ("down_roll", "getup"):
            self.mat_rolled = None
        self.sim_seated = False
        self.attack_has_hit = False
        self.attack_hit_ids.clear()
        self.pose_override = None
        self.pose_angle = 0
        self.tug_idx = 7
        self.draw_offset_x = 0.0
        self.draw_offset_y = 0.0
        self.walking_backward = False
        if new_state == "rope_brace":
            self.rope_bounces = int(self.__dict__.get("rope_bounces", 0)) + 1
        if new_state not in ("rope_run", "rope_brace", "rope_rebound"):
            self.rope_bounces = 0
            self.whipped_run = False
            self.whipped_by = None
            self.whipped_dropkick_used = False
        self.fired_action_events.clear()
        self.impact_hold_timer = 0.0
        if new_state == "down":
            self.ground_stomps_taken = 0
            self.wakeup_mash_saved = 0.0
            self.down_prone = False
            self.mat_over_asked = False
            self.mat_dodged = self.mat_dodged and old_state == "down_roll"
        elif new_state == "hit":
            self.hit_stun_dur = HIT_STUN_LIGHT
            self.down_prone = False
        else:
            # WRC6.2: the 3D get-up pushes up off his front if he went down face-first (render only:
            # the sim's readers of down_prone mean "lying face down now")
            self.getup_prone = bool(new_state == "getup" and (self.down_prone or (old_state == "dive" and mat_work.on(self))))
            self.down_prone = False
        if new_state not in ("down", "getup"):
            self.dropkick_bump = False         # WRC6.2: the self-bump ends when he is up
        if new_state not in ("punch", "kick", "dive"):
            self.attack_momentum = False
        if new_state not in ("punch", "kick"):
            self.strike_variant = ""
        if new_state != "kick":
            self.whip_rebound_dropkick = False
        if new_state not in ("hit", "fall", "corner_stun"):
            self.hit_reaction_variant = ""
        if new_state != "dive":
            self.cage_dive = False
            self.ladder_dive = False
            self.dive_variant = ""
        if new_state not in ("cage_climb", "cage_top", "cage_door"):
            self.cage_wall = ""
            self.cage_escape_prog = 0.0
            self.cage_out_t = 0.0
        if new_state not in ("ladder_climb", "ladder_top"):
            self.ladder_side = ""
            self.ladder_hits_taken = 0

    def is_standing(self) -> bool:
        return self.state in ("idle", "walk", "run", "block", "rope_run", "rope_rebound", "rope_brace", "punch", "kick", "hit", "stomp", "elbow_drop", "knee_drop", "taunt", "dizzy", "corner_stun")

    def can_act(self) -> bool:
        return self.role == "active" and self.state in ("idle", "walk", "run", "block", "rope_run", "rope_rebound")

    def _gravity(self, classic: float) -> float:
        """px/s^2. The 2D game tuned a gravity per move; the 3D game uses one real value for all."""
        return _SS.SIM3D_GRAVITY if self.free_facing else classic

    @property
    def is_sim3d(self) -> bool:
        """A 3D-game wrestler, also during a paired move (which works in 2D axes, free_facing off).
        WRC23.3: timing rules must ask this; asking free_facing gave every throw the 2D down time."""
        return bool(self.free_facing or getattr(self, "_in_pair_frame", False))

    def compute_down_duration(self) -> float:
        base = compute_down_duration_rule(self.damage, self.finisher_stun_timer > 0.0)
        return base * _SS.SIM3D_DOWN_MULT + _SS.SIM3D_DOWN_ADD if self.is_sim3d else base

    def mash_wakeup(self) -> bool:
        """Genesis-style active ground recovery: downed player taps A/B/X/Y to rise faster (capped at 35%)."""
        if self.state != "down":
            return False
        cap = self.down_duration * WAKEUP_MASH_MAX_FRAC
        if self.wakeup_mash_saved >= cap:
            return False
        gain = min(WAKEUP_MASH_REDUCTION, cap - self.wakeup_mash_saved)
        self.wakeup_mash_saved += gain
        self.state_time += gain
        return True

    def record_attack(self, tag: str) -> None:
        self.recent_attacks.append(tag)
        if len(self.recent_attacks) > 4:
            self.recent_attacks.pop(0)

    def limb_wear_for(self, zone: str) -> float:
        """Return current 0..100 wear for 'head', 'torso', or 'legs'."""
        if zone == "head":
            return self.limb_head
        if zone == "legs":
            return self.limb_legs
        return self.limb_torso

    def apply_limb_wear(self, zone: str, amount: float) -> bool:
        """Apply wear to 'head', 'torso', or 'legs'. Returns True the first time that zone crosses 60%."""
        amt = max(0.0, float(amount))
        if amt <= 0.0:
            return False
        attr = "limb_head" if zone == "head" else ("limb_legs" if zone == "legs" else "limb_torso")
        prev = getattr(self, attr)
        nxt = min(100.0, prev + amt)
        setattr(self, attr, nxt)
        if prev < 60.0 <= nxt and zone not in self._limb_callout_fired:
            self._limb_callout_fired.add(zone)
            return True
        return False

    def trigger_taunt(self, sfx: SoundBank) -> bool:
        if not self.can_act() or self.state in ("rope_run", "rope_rebound"):
            return False
        self.start_state("taunt")
        self.vx = self.vy = 0.0
        perk = getattr(self, "taunt_perk", "focus")
        if perk == "spinaroonie":
            self.add_momentum(18.0)
            self.stamina = min(100.0, self.stamina + 18.0)
        elif perk == "finisher_tune":
            self.add_momentum(18.0)
        elif perk == "surge":
            self.add_momentum(16.0)
            self.stamina = min(100.0, self.stamina + 10.0)
        elif perk == "swagger":
            self.add_momentum(15.0)
            self.stamina = min(100.0, self.stamina + 8.0)
        elif perk in ("focus", "intimidate"):
            self.add_momentum(14.0)
            self.stamina = min(100.0, self.stamina + 12.0)
        else:
            self.add_momentum(14.0)
        return True

    def near_downed(self, other: "Wrestler | None") -> bool:
        if other is not None and getattr(other, "dropkick_bump", False):
            return False               # WRC6.2: down off his own dropkick, not knocked down: no cover, no pick-up
        if self.free_facing and other is not None and str(getattr(other, "state", "")) in ("down", "floor_flat", "kneel"):
            # SIM3D: standing wrestlers are kept off the lying body (sim_bodies), so reach is
            # measured to the nearest point of the body, not to its centre.
            cap = sim_bodies.downed_capsule(other)
            if cap is not None and self.outside_ring == other.outside_ring:
                cx, cy = sim_bodies._closest(self.x, self.y, *cap)
                return math.hypot(self.x - cx, self.y - cy) <= (sim_bodies.radius_for(other) + 9.0) * SIM_PX_PER_IN
        return check_ground_interaction_overlap(self, other)

    def add_momentum(self, delta: float, flat: bool = False) -> None:
        # flat: a head start given before the bell, not slowed by the 3D meter rate
        prev = self.momentum
        if delta > 0.0:
            delta = float(delta) * float(getattr(self, "career_mom_mult", 1.0))
            if self.is_sim3d and not flat:
                delta *= match_flow.METER_GAIN * (match_flow.COMEBACK_METER if match_flow.surging(self) else 1.0)
        self.momentum = max(0.0, min(100.0, self.momentum + delta))
        if prev < 100.0 and self.momentum >= 100.0:
            self.finisher_ready_cue = True

    def trigger_punch(self, sfx: SoundBank) -> None:
        if self.state == "top_rope":
            self.trigger_dive(sfx)
            return
        if not self.can_act():
            return
        from_ropes = self.state in ("rope_run", "rope_rebound")
        self.combo_step = (self.combo_step + 1) % 3 if (self.combo_window > 0.0 and not from_ropes) else 0
        self.combo_window = 0.68
        self.start_state("punch")
        self.record_attack("punch")
        self.attack_momentum = from_ropes
        has_any_wpn = bool(self.has_chair or self.weapon_kind or self.has_ladder)
        if from_ropes and not has_any_wpn:
            self.strike_variant = "lariat_heavy" if is_heavy_lariat(self.power_mult, self.weight_class) else "lariat"
        elif not has_any_wpn and (self.roster_id == "flair" or self.strike_flavor.get("sfx_punch") == "chop"):
            self.strike_variant = "chop"
        else:
            self.strike_variant = ""
        fx, fy = self.forward()
        if from_ropes and self.free_facing and getattr(self, "target", None) is not None:
            tgt = self.target
            dx_t, dy_t = tgt.x - self.x, tgt.y - self.y
            d_t = math.hypot(dx_t, dy_t)
            if 10.0 < d_t < 315.0 and (dx_t * fx + dy_t * fy) / d_t > 0.10:
                fx, fy = dx_t / d_t, dy_t / d_t
                self.set_facing_angle(math.atan2(fy, fx))
        spd = 445.0 if from_ropes else (160.0 if self.combo_step == 2 else 118.0)
        self.vx = fx * spd
        if self.free_facing:
            self.vy = fy * spd
        self.stamina = max(0.0, self.stamina - (9.0 if (from_ropes and not has_any_wpn) else 4.0))

    def trigger_spear(self, sfx: SoundBank) -> bool:
        """Explosive Running Spear / Tackle (X while running): low shoulder-drive tackling foes to the mat!"""
        if self.state not in ("rope_run", "rope_rebound") or not self.can_act():
            return False
        self.combo_step = 0
        self.start_state("punch")
        self.record_attack("punch")
        self.attack_momentum = True
        self.strike_variant = "spear"
        self.live_strike_id = "running_spear"
        fx, fy = self.forward()
        if self.free_facing and getattr(self, "target", None) is not None:
            tgt = self.target
            dx_t, dy_t = tgt.x - self.x, tgt.y - self.y
            d_t = math.hypot(dx_t, dy_t)
            if 10.0 < d_t < 335.0 and (dx_t * fx + dy_t * fy) / d_t > 0.05:
                fx, fy = dx_t / d_t, dy_t / d_t
                self.set_facing_angle(math.atan2(fy, fx))
        spd = 485.0
        self.vx = fx * spd
        if self.free_facing:
            self.vy = fy * spd
        self.stamina = max(0.0, self.stamina - 9.0)
        sfx.play("whiff", x=self.x, volume=0.75)
        return True

    def can_whip_rebound_dropkick(self, tgt) -> bool:
        """Narrow contextual check: standing whipper pressing B as their Irish-whipped opponent returns off the ropes."""
        if tgt is None or not can_use_dropkick(self.weight_class, self.speed_mult):
            return False
        if self.outside_ring or getattr(tgt, "outside_ring", False):
            return False
        if getattr(self, "ring_zone", "ring") != getattr(tgt, "ring_zone", "ring"):
            return False
        if not getattr(tgt, "whipped_run", False) or getattr(tgt, "whipped_by", None) is not self:
            return False
        if getattr(tgt, "whipped_dropkick_used", False):
            return False
        if str(getattr(tgt, "state", "")) != "rope_rebound":
            return False
        dx_t, dy_t = tgt.x - self.x, tgt.y - self.y
        d_t = math.hypot(dx_t, dy_t)
        if not (36.0 <= d_t <= 220.0):
            return False
        # Opponent must actually be approaching the whipper (not stopped or running away!)
        approach = (-dx_t) * float(getattr(tgt, "vx", 0.0)) + (-dy_t) * float(getattr(tgt, "vy", 0.0))
        if approach <= 10.0:
            return False
        fx, fy = self.forward()
        dot_f = (dx_t * fx + dy_t * fy) / max(1e-6, d_t)
        return dot_f >= 0.30

    def trigger_kick(self, sfx: SoundBank) -> None:
        if self.state == "top_rope":
            self.trigger_dive(sfx)
            return
        if not self.can_act():
            return
        from_ropes = self.state in ("rope_run", "rope_rebound")
        whip_tgt = getattr(self, "target", None)
        whip_dropkick = (not from_ropes) and self.can_whip_rebound_dropkick(whip_tgt)
        self.combo_step = 0
        self.start_state("kick")
        self.record_attack("kick")
        self.attack_momentum = from_ropes or whip_dropkick
        self.whip_rebound_dropkick = bool(whip_dropkick)
        fx, fy = self.forward()
        if whip_dropkick and whip_tgt is not None:
            whip_tgt.whipped_dropkick_used = True
            dx_t, dy_t = whip_tgt.x - self.x, whip_tgt.y - self.y
            d_t = math.hypot(dx_t, dy_t) or 1.0
            fx, fy = dx_t / d_t, dy_t / d_t
            if self.free_facing:
                self.set_facing_angle(math.atan2(fy, fx))
            else:
                self.facing = "R" if fx >= 0.0 else "L"
        elif self.free_facing and getattr(self, "target", None) is not None:
            tgt = self.target
            dx_t, dy_t = tgt.x - self.x, tgt.y - self.y
            d_t = math.hypot(dx_t, dy_t)
            max_home = 310.0 if from_ropes else 155.0
            min_dot = 0.10 if from_ropes else 0.25
            if 10.0 < d_t < max_home and (dx_t * fx + dy_t * fy) / d_t > min_dot:
                fx, fy = dx_t / d_t, dy_t / d_t
                self.set_facing_angle(math.atan2(fy, fx))
        spd = 450.0 if from_ropes else (40.0 if whip_dropkick else 152.0)
        self.vx = fx * spd
        if self.free_facing:
            self.vy = fy * spd
        if (from_ropes and can_use_dropkick(self.weight_class, self.speed_mult)) or whip_dropkick:
            self.vz = 215.0
            self.strike_variant = "dropkick_v2"
            stam_cost = 6.5
        elif from_ropes and self.weight_class == "super_heavy":
            self.strike_variant = "shblock"
            stam_cost = 4.0
        elif from_ropes and can_use_big_boot(self.weight_class, getattr(self, "ai_style", "")):
            self.strike_variant = "big_boot_running"
            stam_cost = 5.5
        elif not from_ropes and can_use_big_boot(self.weight_class, getattr(self, "ai_style", "")):
            self.strike_variant = "big_boot"
            stam_cost = 5.5
        else:
            self.strike_variant = ""
            stam_cost = 7.0
        self.stamina = max(0.0, self.stamina - stam_cost)

    def trigger_dive(self, sfx: SoundBank, from_cage: bool = False, from_ladder: bool = False, from_apron: bool = False, target: "Wrestler | None" = None, dive_variant: str = "") -> None:
        """Genesis 0x0083CA Dynamic Target Homing Dive + Pack 06 Crossbody & Frog Splash aerial variants!"""
        self.start_state("dive")
        self.attack_momentum = True
        self.cage_dive = from_cage
        self.ladder_dive = from_ladder
        self.dive_variant = str(dive_variant or "")
        if from_apron:
            self.ring_zone = "ring"
            self.outside_ring = False
            self.z = 52.0
            self.vz = 290.0
        elif from_cage or from_ladder:
            self.z = max(140.0 if from_ladder else 145.0, self.z)
            self.vz = 185.0 if from_ladder else 175.0
        elif self.dive_variant == "frog_splash":
            self.z = max(96.0, self.z)
            self.vz = 335.0
            self.stamina = max(0.0, self.stamina - 7.2)
        elif self.dive_variant == "crossbody":
            self.z = max(96.0, self.z)
            self.vz = 255.0
            self.stamina = max(0.0, self.stamina - 5.8)
        elif self.dive_variant in DIVE_ARCS:
            # WRC5.3 archetype top-rope moves: launch speed and the stamina they cost
            self.z = max(96.0, self.z)
            self.vz, cost = DIVE_ARCS[self.dive_variant]
            self.stamina = max(0.0, self.stamina - cost)
        else:
            self.z = max(96.0, self.z)
            self.vz = 265.0

        g = self._gravity(980.0)
        t_air = max(0.32, (self.vz + math.sqrt(self.vz * self.vz + 2.0 * g * max(1.0, self.z))) / g)
        if target is not None and target.outside_ring == self.outside_ring:
            dx = target.x - self.x
            dy = target.y - self.y
            self.facing = "R" if dx >= 0 else "L"
            self.vx = max(-450.0, min(450.0, dx / t_air))
            self.vy = max(-210.0, min(210.0, dy / t_air))
        else:
            fdir = 1.0 if (self.x < 640.0 if (from_cage or from_ladder or from_apron) else self.facing == "R") else -1.0
            self.facing = "R" if fdir > 0 else "L"
            self.vx = fdir * 365.0
            self.vy = 80.0 if self.y < 350.0 else -80.0
        sfx.play("dive_whoosh", x=self.x)
        if from_cage or from_ladder:
            sfx.play("crowd_ooh")

    def trigger_stomp(self, target: "Wrestler", sfx: SoundBank) -> None:
        if target is None:
            return
        self.face_toward(target.x, target.y)
        self.start_state("stomp")

    def trigger_elbow_drop(self, target: "Wrestler", sfx: SoundBank) -> None:
        """Sega Genesis WWF Royal Rumble 0x088 Leaping Elbow Drop (7f x 11, oy=-46)."""
        if target is None:
            return
        self.face_toward(target.x, target.y)
        self.start_state("elbow_drop")
        self.record_attack("elbow_drop")
        dx = target.x - self.x
        dy = target.y - self.y
        self.vx = max(-140.0, min(140.0, dx * 1.45))
        self.vy = max(-70.0, min(70.0, dy * 1.35))
        self.stamina = max(0.0, self.stamina - 6.0)

    def trigger_knee_drop(self, target: "Wrestler", sfx: SoundBank) -> None:
        """Sega Genesis WWF Royal Rumble 0x08E Leaping Knee Drop (7f x 11, oy=-16)."""
        if target is None:
            return
        self.face_toward(target.x, target.y)
        self.start_state("knee_drop")
        self.record_attack("knee_drop")
        dx = target.x - self.x
        dy = target.y - self.y
        self.vx = max(-120.0, min(120.0, dx * 1.35))
        self.vy = max(-60.0, min(60.0, dy * 1.25))
        self.stamina = max(0.0, self.stamina - 5.0)

    def trigger_leg_drop(self, target: "Wrestler", sfx: SoundBank) -> bool:
        """Pack 05 Move 21: Standing / Running Leg Drop (44t, peak z=46, distinct from Hogan's Atomic Leg Drop!)."""
        if target is None or not can_use_pack05_ground_attack(self, "LEG DROP"):
            return False
        self.face_toward(target.x, target.y)
        self.start_state("leg_drop")
        self.record_attack("leg_drop")
        dx = target.x - self.x
        dy = target.y - self.y
        self.vx = max(-150.0, min(150.0, dx * 1.50))
        self.vy = max(-70.0, min(70.0, dy * 1.35))
        self.stamina = max(0.0, self.stamina - 4.2)
        return True

    def trigger_fist_drop(self, target: "Wrestler", sfx: SoundBank) -> bool:
        """Pack 05 Move 22: Bionic Elbow / Theatrical Fist Drop (46t, windup + z=34 hop, universal across 25 legends!)."""
        if target is None:
            return False
        self.face_toward(target.x, target.y)
        self.start_state("fist_drop")
        self.record_attack("fist_drop")
        dx = target.x - self.x
        dy = target.y - self.y
        self.vx = max(-110.0, min(110.0, dx * 1.25))
        self.vy = max(-55.0, min(55.0, dy * 1.20))
        self.stamina = max(0.0, self.stamina - 4.0)
        return True

    def trigger_down_roll(self, roll_dir: float, sfx: SoundBank, roll_x: float = 0.0) -> bool:
        """Sega Genesis WWF Royal Rumble 0x050/0x052 Downed Mat Roll Dodge."""
        if self.state != "down" or self.down_roll_cd > 0.0 or self.z > 2.0:
            return False
        self.down_roll_saved_t = self.state_time
        self.down_roll_dir = 1.0 if roll_dir >= 0.0 else -1.0
        self.down_roll_cd = 0.65
        if mat_work.on(self):                                     # WRC47: across his own body, half round
            self.down_roll_cd = mat_work.ROLL_S + 0.3
            mat_work.start_roll(self, mat_work.side_for(self, roll_x, roll_dir), mat_work.ROLL_S, self.down_prone,
                                mat_work.AWAY_IN)
            asked = self.mat_over_asked
            self.start_state("down_roll")
            self.down_prone, self.mat_over_asked = bool(self.mat_roll["prone"]), asked
        else:
            self.start_state("down_roll")
        sfx.play("whiff", x=self.x, volume=0.55)
        return True

    def trigger_rope_or_corner(self, stick_x: float, ring: WrestlingRing, sfx: SoundBank, stick_y: float = 0.0) -> None:
        if self.state == "top_rope":
            self.z = 0.0
            self.start_state("idle")
            return
        if self.state in ("cage_climb", "cage_top"):
            if self.state == "cage_climb":
                top_z = 116.0 if self.cage_wall == "back" else 138.0
                self.z = min(top_z - 2.0, self.z + 14.0)
                sfx.play("cage_climb", x=self.x)
            return
        if self.state in ("rope_run", "rope_rebound"):
            self.start_state("idle")
            return
        if self.state not in ("idle", "walk", "run", "block") or self.outside_ring:
            return
        # Classic Blue Steel Cage: latch onto back / left / right steel walls to CLIMB!
        if ring.steel_cage:
            wall_hit = ring.nearest_cage_wall(self.x, self.y)
            if wall_hit is not None:
                wall_id, wx, wy = wall_hit
                self.start_state("cage_climb")
                self.cage_wall = wall_id
                self.x, self.y, self.z = wx, wy, 22.0
                self.vx = self.vy = self.vz = 0.0
                self.facing = "R" if wall_id == "right" else ("L" if wall_id == "left" else self.facing)
                ring.trigger_cage_shake(18.0)
                sfx.play("cage_clang", x=self.x)
                return
        corner = ring.nearest_corner(self.x, self.y)
        if corner is not None:
            _, cx, cy = corner
            perch_z = turnbuckle_perch_z(self.weight_class)
            self.x, self.y, self.z = cx, cy, perch_z
            self.corner_target_z = perch_z
            self.corner_climb_t = 0.24
            self.facing = "R" if cx < 640.0 else "L"
            self.start_state("top_rope")
            sfx.play("rope", x=self.x)
            return
        if self.free_facing:
            mag = math.hypot(stick_x, stick_y)
            vx_, vy_ = (stick_x / mag, stick_y / mag) if mag > 0.25 else self.forward()
            self.rope_vec = (vx_, vy_)
            self.rope_dir = 1.0 if vx_ >= 0.0 else -1.0
            self.set_facing_angle(math.atan2(vy_, vx_))
            self.start_state("rope_run")
            return
        if abs(stick_x) > 0.25:
            self.rope_dir = 1.0 if stick_x > 0 else -1.0
        else:
            self.rope_dir = 1.0 if self.facing == "R" else -1.0
        self.facing = "R" if self.rope_dir > 0 else "L"
        self.start_state("rope_run")

    def _through_the_ropes(self, inward: bool) -> None:
        """WRC45: out between the ropes and down off the apron, or under the bottom one with a man after him or badly
        hurt; in on his belly under the bottom rope. It takes as long as it takes (it was 0.42 s, on thin air)."""
        side, along = ring_cross.nearest(*_SS.to_inches(self.x, self.y)[:2])
        near = [w for w in getattr(self, "ring_mates", ()) if w is not self and w.team_id != self.team_id and w.role == "active"
                and not w.outside_ring and w.state in ("idle", "walk", "run", "block", "rope_run", "rope_rebound", "punch", "kick")
                and math.hypot(w.x - self.x, w.y - self.y) < 95.0 * _SS.PX_PER_IN]
        way = "climb" if inward else ("slide" if near or self.damage >= 60.0 else "step")
        along = ring_cross.beside_stairs(side, along)
        ring_cross.begin(self, side, along, inward, way, rate=1.12 if way == "step" else 1.0)

    def toggle_ring_exit_enter(self, ring: WrestlingRing, sfx: SoundBank, stick_x: float = 0.0, stick_y: float = 0.0) -> str:
        """Physical Ring Apron & 4-Sided Ringside transitions (Genesis Zones 0 -> Apron 2/4 -> Ringside 6!)."""
        if not self.can_act():
            return ""
        # SIM3D 4-sided rope-proximity exit / re-entry: must be near the ropes to exit, or near apron to re-enter!
        if getattr(self, "free_facing", False) and hasattr(ring, "nearest_rope_side_inside"):
            from sim_style import APRON_HALF, CENTER_X, CENTER_Y
            wall_out = APRON_HALF + 36.0
            if not self.outside_ring:
                side = ring.nearest_rope_side_inside(self.x, self.y)
                if side is None:
                    return ""
                self.ring_zone = "ringside"
                self.outside_ring = True
                self._through_the_ropes(False)
                ring.trigger_rope_bounce(side, 24.0)
                sfx.play("rope", x=self.x)
                return "RINGSIDE"
            else:
                side = ring.nearest_apron_side_outside(self.x, self.y)
                if side is None:
                    return ""
                self.ring_zone = "ring"
                self.outside_ring = False
                self._through_the_ropes(True)
                ring.trigger_rope_bounce(side, 24.0)
                sfx.play("rope", x=self.x)
                return "IN RING"
        # On Physical Ring Apron -> step back inside ring OR hop down to Left/Right Ringside!
        if self.ring_zone in ("apron_l", "apron_r"):
            want_in = (self.ring_zone == "apron_l" and (stick_x > 0.25 or (abs(stick_x) <= 0.25 and stick_y <= 0.25 and self.facing == "R"))) or (
                self.ring_zone == "apron_r" and (stick_x < -0.25 or (abs(stick_x) <= 0.25 and stick_y <= 0.25 and self.facing == "L"))
            )
            if want_in:
                self.ring_zone = "ring"
                self.outside_ring = False
                min_x, max_x = ring.bounds_at_y(self.y)
                from_left = self.x < 640.0
                self.x = (min_x + 22.0) if from_left else (max_x - 22.0)
                self.z, self.vz = 18.0, 118.0
                self.start_state("idle")
                self.vx = 205.0 if from_left else -205.0
                ring.trigger_rope_bounce("left" if from_left else "right", 24.0)
                sfx.play("rope", x=self.x)
                return "IN RING"
            else:
                side = self.ring_zone
                self.ring_zone = "ringside"
                self.outside_ring = True
                self.x = (self.x - 54.0) if side == "apron_l" else (self.x + 54.0)
                self.x, self.y = ring.clamp_ringside(self.x, max(320.0, self.y + 42.0))
                self.z, self.vz = 26.0, 95.0
                self.start_state("idle")
                if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                    sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
                sfx.play("mat", x=self.x)
                return "RINGSIDE"

        if not self.outside_ring:
            side_rope = ring.near_side_rope(self.x, self.y)
            if side_rope and not ring.steel_cage and not ring.tag_team:
                self.ring_zone = side_rope
                self.outside_ring = False
                self.y = max(ring.min_y + 14.0, min(ring.max_y - 14.0, self.y))
                self.x = ring.apron_x_at_y(side_rope, self.y)
                self.facing = "L" if side_rope == "apron_l" else "R"
                self.z, self.vz = 18.0, 105.0
                self.start_state("idle")
                ring.trigger_rope_bounce("left" if side_rope == "apron_l" else "right", 24.0)
                sfx.play("rope", x=self.x)
                return "RING APRON!"
            self.ring_zone = "ringside"
            self.outside_ring = True
            self.y = 636.0
            self.x = max(140.0, min(1140.0, self.x))
            self.z, self.vz = 24.0, 90.0
            self.start_state("idle")
            ring.trigger_rope_bounce("bottom", 24.0)
            sfx.play("rope", x=self.x)
            return "RINGSIDE"
        else:
            self.ring_zone = "ring"
            self.outside_ring = False
            if self.y < 580.0:
                self.y = max(ring.min_y + 20.0, min(ring.max_y - 20.0, self.y))
                min_x, max_x = ring.bounds_at_y(self.y)
                self.x = (min_x + 22.0) if self.x < 640.0 else (max_x - 22.0)
                ring.trigger_rope_bounce("left" if self.x < 640.0 else "right", 24.0)
            else:
                self.y = ring.max_y - 16.0
                min_x, max_x = ring.bounds_at_y(self.y)
                self.x = max(min_x + 20.0, min(max_x - 20.0, self.x))
                ring.trigger_rope_bounce("bottom", 24.0)
            self.z, self.vz = 18.0, 110.0
            self.start_state("idle")
            sfx.play("rope", x=self.x)
            return "IN RING"

    def take_hit(
        self,
        attacker: "Wrestler",
        heavy: bool,
        sfx: SoundBank,
        is_kick: bool = False,
    ) -> tuple[bool, bool, bool, float, float]:
        if not self.free_facing:
            return self._take_hit_classic(attacker, heavy, sfx, is_kick)
        # Free facing (3D sim style): run the classic reaction rules, then turn the x-only
        # knockback into a push straight away from the attacker on the ground plane.
        push_dir = 1.0 if self.x >= attacker.x else -1.0
        a_vx, a_vy = attacker.vx, attacker.vy
        result = self._take_hit_classic(attacker, heavy, sfx, is_kick)
        dx, dy = self.x - attacker.x, self.y - attacker.y
        d = math.hypot(dx, dy)
        ux, uy = (dx / d, dy / d) if d > 1e-6 else attacker.forward()
        along = self.vx * push_dir
        self.vx, self.vy = ux * along, uy * along
        if (attacker.vx, attacker.vy) != (a_vx, a_vy):
            a_along = -attacker.vx * push_dir
            attacker.vx, attacker.vy = -ux * a_along, -uy * a_along
        self.face_toward(attacker.x, attacker.y)
        return result

    def _take_hit_classic(
        self,
        attacker: "Wrestler",
        heavy: bool,
        sfx: SoundBank,
        is_kick: bool = False,
    ) -> tuple[bool, bool, bool, float, float]:
        self.facing = "L" if attacker.x > self.x else "R"
        push_dir = 1.0 if self.x >= attacker.x else -1.0
        spark_x = (self.x + attacker.x) * 0.5
        spark_y = self.y - (94 if not heavy else 84)
        self.since_hit_timer = 0.0

        has_wpn = bool(attacker.has_chair or attacker.weapon_kind)
        if self.state == "block" and not has_wpn and not attacker.has_ladder:
            if self.block_hold_time <= 0.16:
                attacker.start_state("hit")
                attacker.hit_stun_dur = HIT_STUN_RECOIL
                attacker.vx = -push_dir * 225.0
                attacker.vy = 0.0
                self.add_momentum(8.0)
                self.stamina = min(100.0, self.stamina + 10.0)
                sfx.play("parry", x=spark_x)
                return False, True, True, spark_x, spark_y
            chip = (0.7 if heavy else 0.35) * attacker.power_mult
            self.damage = min(100.0, self.damage + self.sim_dmg_scale * (chip))
            self.vx = push_dir * (175.0 if heavy else 110.0)
            self.hit_flash = 0.06
            self.add_momentum(2.0)
            sfx.play("guard_block", x=spark_x)
            return False, True, False, spark_x, spark_y

        self.hit_flash = 0.14
        self.last_attacker = attacker
        atk_sv = getattr(attacker, "strike_variant", "")
        is_lariat = (
            not is_kick
            and not has_wpn
            and not attacker.has_ladder
            and attacker.state == "punch"
            and attacker.attack_momentum
        )
        is_lariat_heavy = is_lariat and is_heavy_lariat(attacker.power_mult, attacker.weight_class)
        is_chop = (
            not is_kick
            and not has_wpn
            and not attacker.has_ladder
            and not is_lariat
            and attacker.state == "punch"
            and (
                atk_sv in ("chop", "chop_corner")
                or attacker.roster_id == "flair"
                or attacker.strike_flavor.get("sfx_punch") == "chop"
            )
        )
        is_big_boot = (
            is_kick
            and not has_wpn
            and not attacker.has_ladder
            and attacker.state == "kick"
            and atk_sv in ("big_boot", "big_boot_running")
        )
        is_dropkick_v2 = (
            is_kick
            and not has_wpn
            and not attacker.has_ladder
            and attacker.state == "kick"
            and atk_sv == "dropkick_v2"
        )
        is_shblock_kick = (
            is_kick
            and not has_wpn
            and not attacker.has_ladder
            and attacker.state == "kick"
            and atk_sv == "shblock"
        )
        hot_mult = 1.18 if attacker.hot_tag_timer > 0.0 else 1.0
        surge_mult = 1.15 if getattr(attacker, "comeback_surge_timer", 0.0) > 0.0 else 1.0
        aerial_mult = 1.18 if (attacker.state == "dive" and getattr(attacker, "trait", "") == "highflyer_ace") else 1.0
        wpn_d = 8.5 if attacker.weapon_kind == "bell_hammer" else (5.2 if attacker.weapon_kind == "kendo_stick" else (6.5 if has_wpn else 0.0))
        if attacker.ladder_dive:
            base_d = 12.5
        elif attacker.cage_dive:
            base_d = 11.5
        elif attacker.has_ladder:
            base_d = 10.5
        elif wpn_d > 0.0:
            base_d = wpn_d
        elif is_big_boot:
            base_d = (5.2 if atk_sv == "big_boot_running" else 4.4) * (1.06 if attacker.weight_class == "super_heavy" else 1.0)
        elif is_dropkick_v2:
            dk_blend = (0.65 * attacker.speed_mult + 0.35 * attacker.power_mult) / max(0.01, attacker.power_mult)
            base_d = 4.6 * dk_blend
        elif is_shblock_kick:
            base_d = (5.0 * 1.15) if attacker.weight_class == "super_heavy" else 3.4
        elif is_lariat_heavy:
            base_d = 5.0
        elif is_lariat:
            base_d = 4.2
        elif is_chop and not heavy:
            base_d = 2.2
        else:
            base_d = 2.5 if heavy else 1.2
        armor_mult = 0.85 if (getattr(self, "trait", "") == "powerhouse_armor" and not heavy and not has_wpn and not attacker.has_ladder) else 1.0
        dmg = base_d * attacker.power_mult * hot_mult * surge_mult * aerial_mult * armor_mult * toughness_dmg_mult(self) * self.damage_taken_mult
        self.damage = min(100.0, self.damage + self.sim_dmg_scale * (dmg))
        hit_src = (
            "ladder" if attacker.has_ladder else (
                attacker.weapon_kind if attacker.weapon_kind else (
                    "chair" if attacker.has_chair else (
                        "dive" if attacker.state == "dive" else (
                            "big_boot" if is_big_boot else (
                                "dropkick_v2" if is_dropkick_v2 else (
                                    "shoulder_block" if is_shblock_kick else (
                                        "kick" if is_kick else (
                                            "lariat" if is_lariat else (
                                                "chop" if is_chop else "punch"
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
        wear_amt = (
            max(7.0, dmg * 2.1) if is_big_boot else (
                max(6.0, dmg * 2.1) if is_dropkick_v2 else (
                    max(4.5, dmg * 2.1) if is_shblock_kick else (
                        max(4.0, dmg * 2.1) if is_chop else (
                            max(6.5, dmg * 2.1) if is_lariat else dmg * 2.1
                        )
                    )
                )
            )
        )
        self.apply_limb_wear(limb_zone_for_move(hit_src, getattr(attacker, "ai_style", "")), wear_amt)
        was_corner_stun = (self.state == "corner_stun")
        mom_gain = (
            11.0 if (attacker.cage_dive or attacker.ladder_dive) else (
                8.5 if attacker.has_ladder else (
                    6.5 if has_wpn else (
                        8.0 if is_dropkick_v2 else (
                            7.0 if is_big_boot else (
                                5.0 if is_shblock_kick else (
                                    6.0 if is_lariat else (
                                        5.0 if (is_chop and (attacker.roster_id == "flair" or was_corner_stun)) else (
                                            3.0 if (is_chop or heavy) else 1.6
                                        )
                                    )
                                )
                            )
                        )
                    )
                )
            )
        )
        grit_mult = 1.15 if (heavy and getattr(attacker, "trait", "") == "brawler_grit") else 1.0
        attacker.add_momentum(mom_gain * grit_mult * momentum_charisma_mult(attacker) * comeback_momentum_mult(attacker.damage, self.damage))
        self.add_momentum((1.8 if heavy else 1.0) * comeback_momentum_mult(self.damage, attacker.damage))
        self.hits_taken_chain += 1
        self.chain_reset_timer = 1.35
        if is_chop:
            self.consecutive_chops_taken += 1
        else:
            self.consecutive_chops_taken = 0
        was_dizzy = (self.state == "dizzy")
        punch_cue = f"punch_{min(3, attacker.combo_step + 1)}"
        if was_corner_stun:
            self.corner_stun_hits += 1
            if self.corner_stun_hits < 3 and not has_wpn and not attacker.has_ladder:
                corner_bonus = 2.8 if is_chop else 2.2
                self.damage = min(100.0, self.damage + self.sim_dmg_scale * (corner_bonus * attacker.power_mult))
                self.corner_stun_timer = min(2.4, self.corner_stun_timer + 0.65)
                self.vx = 0.0
                if is_chop:
                    attacker.strike_variant = "chop_corner"
                    self.hit_reaction_variant = "corner_chop"
                    sfx.play("chop", x=spark_x)
                    if attacker.roster_id == "flair":
                        sfx.play_crowd_pop(0.35)
                        attacker._pending_trait_callout = "WOOO!!"
                else:
                    sfx.play(punch_cue, x=spark_x)
                return False, False, False, spark_x, spark_y
            self.corner_stun_hits = 0
            self.corner_stun_timer = 0.0

        # Genesis 0x0051B4 Cumulative Hit-Stun / Dizzy Accumulator (-$2F1A)!
        if not was_dizzy:
            dizzy_res = 0.80 if getattr(self, "trait", "") == "powerhouse_armor" else 1.0
            head_mult = limb_head_dizzy_mult(self.limb_head)
            self.dizzy_meter += (46.0 if heavy else 32.0) * (1.0 + self.damage * 0.010) * dizzy_res * head_mult
        else:
            # Bonus impact damage when punishing a STUNNED / groggy opponent!
            self.damage = min(100.0, self.damage + self.sim_dmg_scale * (3.2 * attacker.power_mult))

        # RC2 Legend Comeback Surge ("HULK UP!!" / "WARRIOR RUSH!!" / "NEVER GIVE UP!!")
        hulk_triggered = False
        if (
            getattr(self, "trait", "") == "hulk_up"
            and not getattr(self, "comeback_surge_used", False)
            and self.damage >= 75.0
            and not was_dizzy
            and not was_corner_stun
            and not has_wpn
            and not attacker.has_ladder
            and not attacker.ladder_dive
            and not attacker.cage_dive
            and self.hits_taken_chain < MAX_STANDING_HIT_CHAIN
        ):
            self.comeback_surge_used = True
            self.comeback_surge_timer = 4.0
            self.dizzy_meter = 0.0
            self.add_momentum(22.0)
            self._pending_trait_callout = trait_comeback_banner(self.roster_id)
            sfx.play("finisher_ready")
            sfx.play_crowd_pop(0.95)
            hulk_triggered = True

        # Standing combo that fills dizzy_meter stuns the defender upright (groggy window for Spear/Grapple/Finisher!)
        # while running strikes, weapons, or hits on an ALREADY stunned foe blast straight into a heavy knockdown!
        stun_ready = (
            (not was_dizzy)
            and (not hulk_triggered)
            and (not was_corner_stun)
            and (not has_wpn)
            and (not attacker.has_ladder)
            and (not attacker.attack_momentum)
            and (not is_lariat)
            and (not is_big_boot)
            and (not is_dropkick_v2)
            and (not is_shblock_kick)
            and self.dizzy_meter >= 80.0
        )
        knockdown = (
            (not hulk_triggered)
            and (not stun_ready)
            and (
                (match_flow.strike_floors(self, heavy) if self.is_sim3d else was_dizzy)        # WRC32
                or was_corner_stun
                or has_wpn
                or attacker.has_ladder
                or attacker.ladder_dive
                or attacker.cage_dive
                or is_lariat
                or is_big_boot
                or is_dropkick_v2
                or is_shblock_kick
                or bool(attacker.attack_momentum)
                or (is_chop and (self.consecutive_chops_taken >= 3 or self.limb_torso >= 65.0))
                or (heavy and (self.damage >= 42.0 or self.dizzy_meter >= 90.0) and not self.is_sim3d)
                or self.hits_taken_chain >= MAX_STANDING_HIT_CHAIN * (2 if self.is_sim3d else 1)      # WRC32
            )
        )

        if attacker.has_ladder:
            self.hits_taken_chain = 0
            self.dizzy_meter = 0.0
            self.add_momentum(-6.0)
            self.start_state("fall")
            self.vx = push_dir * 450.0
            self.vy = (self.y - attacker.y) * 0.45
            self.vz = 335.0
            sfx.play("ladder_bash", x=spark_x)
            sfx.play("crowd_ooh")
        elif attacker.weapon_kind == "kendo_stick":
            attacker.weapon_uses = max(0, attacker.weapon_uses - 1)
            if attacker.weapon_uses <= 0:
                attacker.weapon_kind = ""
            self.hits_taken_chain = 0
            self.dizzy_meter = 0.0
            self.add_momentum(-4.0)
            self.start_state("fall")
            self.vx = push_dir * 380.0
            self.vy = (self.y - attacker.y) * 0.45
            self.vz = 290.0
            sfx.play("chop", x=spark_x)
            sfx.play("crowd_ooh")
        elif attacker.weapon_kind == "bell_hammer":
            attacker.weapon_kind = ""
            attacker.weapon_uses = 0
            self.hits_taken_chain = 0
            self.dizzy_meter = 0.0
            self.add_momentum(-6.5)
            self.start_state("fall")
            self.vx = push_dir * 440.0
            self.vy = (self.y - attacker.y) * 0.45
            self.vz = 340.0
            sfx.play_bell_start()
            sfx.play("chair", x=spark_x)
            sfx.play("crowd_ooh")
        elif attacker.has_chair or attacker.weapon_kind == "chair":
            attacker.has_chair = False
            attacker.weapon_kind = ""
            attacker.weapon_uses = 0
            self.hits_taken_chain = 0
            self.dizzy_meter = 0.0
            self.add_momentum(-5.0)
            self.start_state("fall")
            self.vx = push_dir * 420.0
            self.vy = (self.y - attacker.y) * 0.45
            self.vz = 325.0
            sfx.play("chair", x=spark_x)
            sfx.play("crowd_ooh")
        elif knockdown:
            self.hits_taken_chain = 0
            self.consecutive_chops_taken = 0
            self.dizzy_meter = 0.0
            self.dizzy_timer = 0.0
            self.add_momentum(-3.5)
            self.start_state("fall")
            if is_lariat:
                self.hit_reaction_variant = "lariat_spin" if is_lariat_heavy else "lariat_flip"
                self.vx = push_dir * (435.0 if is_lariat_heavy else 390.0)
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 345.0 if is_lariat_heavy else 305.0
                attacker.add_momentum(4.5)
                sfx.play("punch_3", x=spark_x)
                sfx.play("impact_grunt_heavy", x=spark_x)
                sfx.play_crowd_pop(0.70 if is_lariat_heavy else 0.55)
            elif is_big_boot:
                self.hit_reaction_variant = "boot_jaw"
                self.vx = push_dir * (410.0 if atk_sv == "big_boot_running" else 360.0)
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 315.0
                attacker.add_momentum(4.0)
                sfx.play("kick", x=spark_x)
                sfx.play("impact_grunt_heavy", x=spark_x)
                sfx.play_crowd_pop(0.65)
            elif is_dropkick_v2:
                self.hit_reaction_variant = "dk_blast"
                self.vx = push_dir * 400.0
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 310.0
                attacker.add_momentum(4.5)
                sfx.play("kick", x=spark_x)
                sfx.play("impact_grunt", x=spark_x)
                sfx.play_crowd_pop(0.70)
            elif atk_sv == "spear":
                self.damage = min(100.0, self.damage + self.sim_dmg_scale * (3.5 * attacker.power_mult))
                self.vx = push_dir * 455.0
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 335.0
                attacker.add_momentum(6.0)
                sfx.play("slam_heavy", x=spark_x)
                sfx.play("shoulder_bump", x=spark_x)
                sfx.play("impact_grunt_heavy", x=spark_x)
                sfx.play_crowd_pop(0.85)
            elif is_shblock_kick:
                self.hit_reaction_variant = "shblock_chest"
                self.vx = push_dir * 385.0
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 290.0
                sfx.play("shoulder_bump", x=spark_x)
                sfx.play("lockup", x=spark_x)
            else:
                self.vx = push_dir * (390.0 if attacker.attack_momentum else 295.0)
                self.vy = (self.y - attacker.y) * 0.45
                self.vz = 305.0
                if is_chop:
                    sfx.play("chop", x=spark_x)
                    if attacker.roster_id == "flair":
                        sfx.play_crowd_pop(0.35)
                        attacker._pending_trait_callout = "WOOO!!"
                else:
                    sfx.play("kick" if (is_kick or attacker.attack_momentum) else "punch_3", x=spark_x)
                sfx.play("impact_grunt_heavy", x=spark_x)
        elif self.dizzy_meter >= 80.0:
            self.dizzy_meter = 0.0
            self.hits_taken_chain = 0
            self.dizzy_timer = 2.6 + 1.1 * (self.damage / 100.0)
            self.start_state("dizzy")
            self.vx = push_dir * 125.0
            self.vy = 0.0
            sfx.play("chop" if is_chop else ("kick" if is_kick else punch_cue), x=spark_x)
            sfx.play("impact_grunt", x=spark_x)
            sfx.play("dizzy", x=self.x)
        else:
            self.gut_hit = is_kick
            self.start_state("hit")
            if is_chop:
                self.hit_reaction_variant = "chest_chop"
            self.hit_stun_dur = hit_stun_duration_for(heavy, is_kick, attacker.attack_momentum) * (_SS.SIM3D_HITSTUN_MULT if self.is_sim3d else 1.0)
            self.vx = push_dir * (275.0 if (heavy or is_kick) else 240.0)
            self.vy = 0.0
            if is_chop:
                sfx.play("chop", x=spark_x)
                if attacker.roster_id == "flair":
                    sfx.play_crowd_pop(0.35)
                    attacker._pending_trait_callout = "WOOO!!"
            else:
                sfx.play("kick" if is_kick else punch_cue, x=spark_x)
            sfx.play("impact_grunt_heavy" if (heavy or is_kick) else "impact_grunt", x=spark_x)

        return knockdown, False, False, spark_x, spark_y

    def take_stomp(self, attacker: "Wrestler", sfx: SoundBank) -> tuple[float, float]:
        self.hit_flash = 0.12
        self.since_hit_timer = 0.0
        self.damage = min(100.0, self.damage + self.sim_dmg_scale * (1.5 * attacker.power_mult))
        self.apply_limb_wear("legs", 3.5 * attacker.power_mult)
        attacker.add_momentum(1.6 * comeback_momentum_mult(attacker.damage, self.damage))
        self.z = 16.0
        self.vz = 95.0
        self.ground_stomps_taken += 1
        if self.ground_stomps_taken <= MAX_STOMP_EXTENSIONS:
            self.state_time = max(0.0, self.state_time - 0.25)
            self.down_duration = self.compute_down_duration()
        else:
            # Anti-stomp-lock protection: 3rd consecutive ground stomp forces protected roll-up!
            self.start_state("getup")
            self.wakeup_guard = 0.55
        sfx.play("stomp", x=self.x)
        return self.x, self.y - 24.0

    def take_ground_drop(self, attacker: "Wrestler", heavy: bool, sfx: SoundBank) -> tuple[float, float]:
        """Impact reaction for Genesis RR Elbow/Knee Drops + Pack 05 Leg Drop & Bionic Fist Drop."""
        self.hit_flash = 0.14
        self.since_hit_timer = 0.0
        atk_st = getattr(attacker, "state", "")
        if atk_st == "leg_drop":
            stat_m = 0.55 * getattr(attacker, "speed_mult", 1.0) + 0.45 * attacker.power_mult
            dmg = 3.2 * stat_m * getattr(self, "damage_taken_mult", 1.0)
            self.damage = min(100.0, self.damage + self.sim_dmg_scale * (dmg))
            self.apply_limb_wear("head", max(5.5, dmg * 1.8))
            attacker.add_momentum(6.0 * comeback_momentum_mult(attacker.damage, self.damage))
            self.z = 18.0
            self.vz = 115.0
            self.ground_stomps_taken += 1
            if self.ground_stomps_taken <= MAX_STOMP_EXTENSIONS:
                self.down_duration = min(4.2, max(self.down_duration, self.compute_down_duration()) + 0.35)
                self.state_time = max(0.0, self.state_time - 0.35)
            else:
                self.start_state("getup")
                self.wakeup_guard = 0.55
            if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
            sfx.play("slam", x=self.x)
            sfx.play("impact_grunt", x=self.x)
            return self.x, self.y - 26.0
        if atk_st == "fist_drop":
            dmg = 3.0 * attacker.power_mult * getattr(self, "damage_taken_mult", 1.0)
            self.damage = min(100.0, self.damage + self.sim_dmg_scale * (dmg))
            self.apply_limb_wear("head", max(5.0, dmg * 1.7))
            attacker.add_momentum(10.0 * comeback_momentum_mult(attacker.damage, self.damage))
            self.z = 16.0
            self.vz = 100.0
            self.ground_stomps_taken += 1
            if self.ground_stomps_taken <= MAX_STOMP_EXTENSIONS:
                self.state_time = max(0.0, self.state_time - 0.30)
                self.down_duration = self.compute_down_duration()
            else:
                self.start_state("getup")
                self.wakeup_guard = 0.55
            sfx.play("punch_3", x=self.x)
            if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
            sfx.play("mat", x=self.x)
            sfx.play_crowd_pop(0.35)
            return self.x, self.y - 28.0
        dmg = (3.4 if heavy else 2.5) * attacker.power_mult * getattr(self, "damage_taken_mult", 1.0)
        self.damage = min(100.0, self.damage + self.sim_dmg_scale * (dmg))
        self.apply_limb_wear("torso" if heavy else "legs", dmg * 2.2)
        attacker.add_momentum((3.2 if heavy else 2.4) * comeback_momentum_mult(attacker.damage, self.damage))
        self.z = 22.0 if heavy else 16.0
        self.vz = 140.0 if heavy else 105.0
        self.ground_stomps_taken += 1
        if self.ground_stomps_taken <= MAX_STOMP_EXTENSIONS:
            self.state_time = max(0.0, self.state_time - (0.38 if heavy else 0.30))
            self.down_duration = self.compute_down_duration()
        else:
            self.start_state("getup")
            self.wakeup_guard = 0.55
        if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
            sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
        sfx.play("slam" if heavy else "stomp", x=self.x)
        return self.x, self.y - 26.0

    def update(
        self,
        dt: float,
        move_x: float,
        move_y: float,
        blocking: bool,
        target: "Wrestler | None",
        ring: WrestlingRing,
        sfx: SoundBank,
    ) -> bool:
        if self.local_hit_stop > 0.0:
            self.local_hit_stop = max(0.0, self.local_hit_stop - dt)
            return False
        mat_impact = False
        prev_st_t = self.state_time
        self.state_time += dt
        self.anim_time += dt
        if self.impact_hold_timer > 0.0:
            self.impact_hold_timer = max(0.0, self.impact_hold_timer - dt)
        if self.down_roll_cd > 0.0:
            self.down_roll_cd = max(0.0, self.down_roll_cd - dt)

        # Phase 4: Unified one-shot timeline event firing (fires <=1x even across slow/catch-up frames!)
        manifest = resolve_action_manifest(self)
        if manifest.events:
            m_dur = max(1e-4, manifest.duration)
            for ev in drain_timeline_events(
                manifest.events,
                prev_st_t / m_dur,
                self.state_time / m_dur,
                self.fired_action_events,
            ):
                if ev.kind == "sfx":
                    if ev.payload == "crowd_pop":
                        sfx.play_crowd_pop(0.55)
                    elif ev.payload == "crowd_pop_035":
                        sfx.play_crowd_pop(0.35)
                    else:
                        sfx.play(ev.payload, x=self.x)
        if self.combo_window > 0.0:
            self.combo_window = max(0.0, self.combo_window - dt)
        if self.post_interaction_grace_ticks > 0:
            self.post_interaction_grace_ticks -= 1
        if self.buf_ticks > 0:
            self.buf_ticks -= 1
            self.buf_timer = self.buf_ticks * FIXED_DT
            if self.buf_ticks <= 0:
                self.clear_buffer()
        elif self.buf_timer > 0.0:
            self.buf_timer = max(0.0, self.buf_timer - dt)
            if self.buf_timer <= 0.0:
                self.clear_buffer()
        if self.chain_reset_timer > 0.0:
            self.chain_reset_timer -= dt
            if self.chain_reset_timer <= 0.0:
                self.hits_taken_chain = 0
        if self.hit_flash > 0.0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.finisher_stun_timer > 0.0:
            self.finisher_stun_timer = max(0.0, self.finisher_stun_timer - dt)
        if self.wakeup_guard > 0.0:
            self.wakeup_guard = max(0.0, self.wakeup_guard - dt)
        if self.hot_tag_timer > 0.0:
            self.hot_tag_timer = max(0.0, self.hot_tag_timer - dt)
        if getattr(self, "comeback_surge_timer", 0.0) > 0.0:
            self.comeback_surge_timer = max(0.0, self.comeback_surge_timer - dt)
        if self.tag_cooldown > 0.0:
            self.tag_cooldown = max(0.0, self.tag_cooldown - dt)
        if self.save_cooldown > 0.0:
            self.save_cooldown = max(0.0, self.save_cooldown - dt)
        if self.run_bump_cd > 0.0:
            self.run_bump_cd = max(0.0, self.run_bump_cd - dt)
        if self.step_dust_cd > 0.0:
            self.step_dust_cd = max(0.0, self.step_dust_cd - dt)
        if self.turn_pivot_timer > 0.0:
            self.turn_pivot_timer = max(0.0, self.turn_pivot_timer - dt)
        if self.mat_squash_timer > 0.0:
            self.mat_squash_timer = max(0.0, self.mat_squash_timer - dt)
        if self.dizzy_meter > 0.0 and self.state not in ("hit", "dizzy", "fall"):
            self.dizzy_meter = max(0.0, self.dizzy_meter - 5.5 * dt)
        if self.finisher_ready_cue:
            self.finisher_ready_cue = False
            sfx.play("finisher_ready")

        ring_cross.step(self, dt)                    # WRC45: on his way through the ropes
        # Tag Team Apron Partner: stand outside team corner, slowly recover HP & stamina!
        if self.role == "apron":
            ax, ay, afac = TAG_APRON_POS.get(self.team_id, (192.0, 268.0, "R"))
            self.x, self.y, self.z = ax, ay, 0.0
            self.vx = self.vy = self.vz = 0.0
            self.facing = afac
            self.outside_ring = False
            self.stamina = min(100.0, self.stamina + 28.0 * dt)
            if self.damage > 0.0:
                tier_floor = math.floor(self.damage / 25.0) * 25.0
                if self.damage > tier_floor:
                    self.damage = max(tier_floor, self.damage - 1.8 * dt)
            if self.state == "punch":
                if self.state_time >= 0.30:
                    self.start_state("idle")
            elif self.state != "celebrate":
                self.state = "idle"
            return False

        if self.state in ("idle", "walk", "down", "block"):
            stam_rate = (16.8 if getattr(self, "trait", "") == "brawler_grit" else 14.0) * stamina_regen_mult(self)
            self.stamina = min(100.0, self.stamina + stam_rate * dt)
            self.since_hit_timer += dt
            if self.state in ("idle", "walk", "block") and self.since_hit_timer >= 4.5 and self.damage > 0.0:
                tier_floor = math.floor(self.damage / 25.0) * 25.0
                if self.damage > tier_floor:
                    self.damage = max(tier_floor, self.damage - 0.9 * dt)

        # Eliminated Royal Rumble wrestler: physically fly OVER the top rope onto the ringside floor!
        if self.role == "eliminated":
            import sim_style as _SS_EL
            out_min_x = float(getattr(ring, "outer_min_x", _SS_EL.CENTER_X - _SS_EL.FLOOR_HALF))
            out_max_x = float(getattr(ring, "outer_max_x", _SS_EL.CENTER_X + _SS_EL.FLOOR_HALF))
            out_min_y = float(getattr(ring, "outer_min_y", _SS_EL.CENTER_Y - _SS_EL.FLOOR_HALF))
            out_max_y = float(getattr(ring, "outer_max_y", _SS_EL.CENTER_Y + _SS_EL.FLOOR_HALF))
            if self.state == "fall":
                self.x += self.vx * dt
                self.y += self.vy * dt
                self.z += self.vz * dt
                self.vz -= 980.0 * dt
                self.pose_angle = (self.pose_angle + (360.0 if self.vx >= 0.0 else -360.0) * dt) % 360.0
                # Clamp to outer arena barricade while keeping clear of the ring interior
                self.x = max(out_min_x + 24.0, min(out_max_x - 24.0, self.x))
                self.y = max(out_min_y + 24.0, min(out_max_y - 24.0, self.y))
                if self.z <= 0.0:
                    self.z = 0.0
                    self.vz = 0.0
                    self.vx *= 0.22
                    self.vy *= 0.22
                    self.pose_angle = 0.0
                    self.start_state("down")
                    self.down_duration = 1.65
                    if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                        sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
                    sfx.play("slam_heavy", x=self.x)
            elif self.state == "down":
                self.x += self.vx * dt
                self.y += self.vy * dt
                self.vx *= max(0.0, 1.0 - 6.0 * dt)
                self.vy *= max(0.0, 1.0 - 6.0 * dt)
                self.x = max(out_min_x + 24.0, min(out_max_x - 24.0, self.x))
                self.y = max(out_min_y + 24.0, min(out_max_y - 24.0, self.y))
                if self.state_time >= max(0.9, float(getattr(self, "down_duration", 1.65))):
                    self.start_state("getup")
            elif self.state == "getup":
                if self.state_time >= 0.85:
                    self.start_state("walk_off")
            return False

        if self.role != "active":
            return False

        if self.state in ("grapple", "paired", "throw_atk", "throw_vic", "pull_atk", "pull_vic", "pin_atk", "pin_vic", "sub_atk", "sub_vic", "celebrate"):
            return False

        if self.state == "taunt":
            self.vx *= 0.80
            self.vy *= 0.80
            if self.state_time >= manifest.duration:
                self.start_state("idle")
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.clamp_to_ring(ring, sfx)
            return False

        if self.state == "top_rope":
            self.vx = self.vy = 0.0
            if self.corner_climb_t > 0.0:
                self.corner_climb_t = max(0.0, self.corner_climb_t - dt)
            if target is not None:
                self.facing = "R" if target.x >= self.x else "L"
            return False

        if self.state == "ladder_climb":
            self.vx = self.vy = 0.0
            climb_spd = 62.0 - (self.damage / 100.0) * 22.0
            if move_y < -0.25:
                self.z += climb_spd * dt
                self.anim_dist += climb_spd * dt
            elif move_y > 0.35:
                self.z -= 92.0 * dt
                if self.z <= 8.0:
                    self.z = 0.0
                    self.start_state("idle")
                    return False
            if self.z >= 90.0:
                self.z = 94.0
                self.state = "ladder_top"
                self.state_time = 0.0
                sfx.play("ladder_climb", x=self.x)
            return False

        if self.state == "ladder_top":
            self.vx = self.vy = 0.0
            if move_y > 0.45:
                self.state = "ladder_climb"
                self.z = 78.0
            return False

        if self.state == "cage_climb":
            self.vx = self.vy = 0.0
            top_z = 116.0 if self.cage_wall == "back" else 138.0
            climb_spd = 66.0 - (self.damage / 100.0) * 24.0
            if move_y < -0.25:
                self.z += climb_spd * dt
                self.anim_dist += climb_spd * dt
            elif move_y > 0.35:
                self.z -= 94.0 * dt
                if self.z <= 6.0:
                    self.z = 0.0
                    self.start_state("idle")
                    return False
            if self.z >= top_z - 6.0:
                self.z = top_z
                self.state = "cage_top"
                self.state_time = 0.0
                ring.trigger_cage_shake(24.0)
                sfx.play("cage_clang", x=self.x)
            return False

        if self.state == "cage_top":
            # Pinfall / Submission ONLY (NO ESCAPE!) — perch atop the towering blue cage to launch a Superfly Dive!
            self.vx = self.vy = 0.0
            if target is not None:
                self.facing = "R" if target.x >= self.x else "L"
            if move_y > 0.45 and not cage_escape.is_out(self):
                top_z = 116.0 if self.cage_wall == "back" else 138.0
                self.state = "cage_climb"
                self.z = top_z - 18.0
            return False

        if self.state == "dive":
            self.vz -= self._gravity(980.0) * dt
            self.z += self.vz * dt
            if self.z <= 0.0:
                high_dive = self.cage_dive or self.ladder_dive
                self.z = self.vz = 0.0
                self.vx *= 0.25
                self.vy *= 0.25
                self.start_state("getup")
                if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                    sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
                sfx.play("slam_heavy" if high_dive else "slam", x=self.x)
                ring.trigger_mat_bounce(125.0 if high_dive else 105.0)
                mat_impact = True

        elif self.state in ("idle", "walk", "run", "block"):
            # Crisp hop gravity settle after stepping through ropes onto apron/ringside
            if self.z > 0.0 or self.vz != 0.0:
                self.vz -= self._gravity(980.0) * dt
                self.z = max(0.0, self.z + self.vz * dt)
                if self.z == 0.0:
                    self.vz = 0.0
            # Always keep eyes locked on active target when standing or close-quarters boxing;
            # in SIM3D, when walking across the ring (or repositioning away), turn naturally into the stride!
            lock_tgt = (
                target
                if (target is not None and target.role == "active" and self.ring_zone not in ("apron_l", "apron_r"))
                else None
            )
            mag_pre = math.hypot(move_x, move_y)
            free_turn_walk = False
            turned_this_tick = False
            if self.free_facing and not blocking and mag_pre > 0.12 and self.ring_zone not in ("apron_l", "apron_r"):
                if lock_tgt is None:
                    free_turn_walk = True
                else:
                    dx_l, dy_l = lock_tgt.x - self.x, lock_tgt.y - self.y
                    dist_l = math.hypot(dx_l, dy_l)
                    # WrestleFest / Fire Pro / Boxing ring craft: keep eyes & chest squared toward opponent
                    # across normal engagement range (<= 290 px) so wrestlers backpedal and circle
                    # face-to-face instead of turning their backs! Only turn away on cross-ring travel.
                    if dist_l > 290.0:
                        free_turn_walk = True
            if free_turn_walk:
                self._turn_toward(move_x / mag_pre, move_y / mag_pre, dt)
                turned_this_tick = True
            elif lock_tgt is not None and self.free_facing:
                self._turn_toward(lock_tgt.x - self.x, lock_tgt.y - self.y, dt)
                turned_this_tick = True
            elif lock_tgt is not None and abs(lock_tgt.x - self.x) > FACING_LOCK_HYSTERESIS_X:
                self.facing = "R" if lock_tgt.x > self.x else "L"
            if blocking:
                if self.state != "block":
                    self.block_hold_time = 0.0
                else:
                    self.block_hold_time += dt
                self.state = "block"
                if self.free_facing:
                    from sim_style import SIM3D_BLOCK_BRAKE_TAU, SIM3D_STOP_SNAP_VEL
                    b_damp = math.exp(-dt / max(1e-4, SIM3D_BLOCK_BRAKE_TAU))
                    self.vx *= b_damp
                    self.vy *= b_damp
                    if math.hypot(self.vx, self.vy) < SIM3D_STOP_SNAP_VEL * 0.5:
                        self.vx = self.vy = 0.0
                else:
                    self.vx *= 0.62
                    self.vy *= 0.62
                self.walk_depth_dir = 0
                self.walking_backward = False
            else:
                self.block_hold_time = 0.0
                if self.state == "block":
                    self.state = "idle"
                mag = math.hypot(move_x, move_y)
                if mag > 0.05:
                    nx, ny = move_x / mag, move_y / mag
                    tired = stamina_fatigue_mult(self.stamina)
                    hot_spd = 1.22 if self.hot_tag_timer > 0.0 else (1.18 if getattr(self, "comeback_surge_timer", 0.0) > 0.0 else 1.0)
                    if self.ring_zone in ("apron_l", "apron_r"):
                        target_vx = 0.0
                        target_vy = ny * 138.0 * self.speed_mult * tired
                        self.walking_backward = False
                        if abs(nx) > 0.35:
                            self.facing = "R" if nx > 0 else "L"
                    else:
                        # Opponent-locked stance: walk backwards smoothly ONLY when squared up close;
                        # when turning naturally across the ring (free_turn_walk), stride forward at full speed!
                        if lock_tgt is not None and not free_turn_walk:
                            fx, fy = self.forward()
                            self.walking_backward = (nx * fx + ny * fy) < -0.20
                        else:
                            self.walking_backward = False
                            if self.free_facing and not turned_this_tick:
                                self._turn_toward(nx, ny, dt)
                                turned_this_tick = True
                            elif not self.free_facing and abs(nx) > 0.15:
                                self.facing = "R" if nx > 0 else "L"
                        # Genesis-calibrated X-to-Y perspective walk + crisp boot traction + subtle leg-wear limp!
                        leg_mult = limb_speed_mult(self.limb_legs)
                        back_mult = BACKPEDAL_SPEED_MULT if self.walking_backward else 1.0
                        target_vx = nx * self.walk_speed_x * self.speed_mult * tired * hot_spd * leg_mult * back_mult
                        target_vy = ny * self.walk_speed_y * self.speed_mult * tired * hot_spd * leg_mult
                        if self.free_facing:
                            target_vy *= back_mult      # isotropic plane: backpedal is slower in any direction
                    if self.free_facing:
                        from sim_style import SIM3D_ACCEL_RATE
                        accel = 1.0 - math.exp(-dt * SIM3D_ACCEL_RATE)
                    else:
                        accel = min(1.0, dt * WALK_ACCEL_RATE)
                    self.vx += (target_vx - self.vx) * accel
                    self.vy += (target_vy - self.vy) * accel
                    # Subtle 3/4 turned walk sprite when walking mostly UP/DOWN in the ring!
                    if abs(ny) > abs(nx) * 1.15:
                        self.walk_depth_dir = -1 if ny < 0 else 1
                    else:
                        self.walk_depth_dir = 0
                    self.state = "walk"
                else:
                    if self.free_facing:
                        from sim_style import SIM3D_BRAKE_TAU, SIM3D_STOP_SNAP_VEL
                        damp = math.exp(-dt / max(1e-4, SIM3D_BRAKE_TAU))
                        self.vx *= damp
                        self.vy *= damp
                        snap_v = SIM3D_STOP_SNAP_VEL
                    else:
                        self.vx *= WALK_STOP_DAMP
                        self.vy *= WALK_STOP_DAMP
                        snap_v = WALK_STOP_SNAP_VEL
                    self.walk_depth_dir = 0
                    self.walking_backward = False
                    if math.hypot(self.vx, self.vy) < snap_v:
                        self.vx = self.vy = 0.0
                        self.state = "idle"
            step_delta = math.hypot(self.vx, self.vy) * dt
            if self.walking_backward and self.walk_depth_dir == 0 and "walk_back" not in self.anims:
                # Reverse side-walk stride frames when backpedaling without dedicated angles16 walk_back art
                self.anim_dist -= step_delta
            else:
                self.anim_dist += step_delta

        elif self.state == "dizzy":
            self.vx *= 0.72
            self.vy *= 0.72
            self.dizzy_timer -= dt
            if self.dizzy_timer <= 0.0:
                self.dizzy_timer = 0.0
                self.start_state("idle")

        elif self.state == "corner_stun":
            self.vx = self.vy = 0.0
            self.corner_stun_timer -= dt
            if self.corner_stun_timer <= 0.0:
                self.corner_stun_timer = 0.0
                self.corner_stun_hits = 0
                self.start_state("idle")

        elif self.state == "rope_brace":
            self.vx = self.vy = 0.0
            self.rope_brace_timer -= dt
            dur_b = max(0.05, float(getattr(self, "rope_brace_dur", 0.22)))
            u_b = max(0.0, min(1.0, 1.0 - self.rope_brace_timer / dur_b))
            if self.free_facing:
                # the ropes give: the body sinks into them and is thrown back out (it used to stop
                # dead from a full run, hold still, then leave at full speed)
                cpos = getattr(self, "rope_contact_pos", None)
                nrm = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}.get(
                    str(getattr(self, "rope_contact_side", "")))
                if cpos is not None and nrm is not None:
                    sink = _SS.SIM3D_ROPE_SINK * math.sin(math.pi * u_b) * min(1.3, getattr(self, "mass", 1.0) ** 0.5)
                    self.x, self.y = cpos[0] + nrm[0] * sink, cpos[1] + nrm[1] * sink
                # Smooth athletic shoulder-pivot across the cable brace so launch faces rebound cleanly!
                # (WRC36: round by two thirds of it, so it is his back that meets the ropes)
                u_t = min(1.0, u_b / 0.66)
                e_b = u_t * u_t * (3.0 - 2.0 * u_t)
                ang_b = float(getattr(self, "rope_in_angle", 0.0)) + float(getattr(self, "rope_pivot_delta", math.pi)) * e_b
                self.set_facing_angle(ang_b)
            if self.rope_brace_timer <= 0.0:
                if self.free_facing:
                    # Guarantee a crisp inward spring bounce off the ropes (never scrapes along the cable!)
                    nrm_in = {"left": (1.0, 0.0), "right": (-1.0, 0.0), "top": (0.0, 1.0), "bottom": (0.0, -1.0)}.get(
                        str(getattr(self, "rope_contact_side", "")))
                    if nrm_in is not None:
                        rvx, rvy = self.rope_vec
                        in_dot = rvx * nrm_in[0] + rvy * nrm_in[1]
                        if in_dot < 0.65:
                            rvx = rvx * 0.45 + nrm_in[0] * 0.85
                            rvy = rvy * 0.45 + nrm_in[1] * 0.85
                            rmag = max(1e-4, math.hypot(rvx, rvy))
                            self.rope_vec = (rvx / rmag, rvy / rmag)
                            self.rope_dir = 1.0 if self.rope_vec[0] >= 0.0 else -1.0
                        # Spring push cleanly off the cable line on launch
                        cpos = getattr(self, "rope_contact_pos", None)
                        if cpos is not None:
                            self.x = cpos[0] + nrm_in[0] * 12.0
                            self.y = cpos[1] + nrm_in[1] * 12.0
                    self.set_facing_angle(math.atan2(self.rope_vec[1], self.rope_vec[0]))
                else:
                    self.facing = "R" if self.rope_dir > 0 else "L"
                self.rope_contact_side = ""
                self.rope_release_seq = int(getattr(self, "rope_release_seq", 0)) + 1
                self.start_state("rope_rebound")

        elif self.state == "rope_run":
            self.stamina = max(0.0, self.stamina - 12.0 * dt)
            if self.free_facing:
                rvx, rvy = self.rope_vec
                # Forced Irish Whip runs straight along whip vector into the ropes/corner (never curves in circles!)
                if not getattr(self, "whipped_run", False):
                    m_mag = math.hypot(move_x, move_y)
                    if m_mag > 0.20:
                        tx_d, ty_d = move_x / m_mag, move_y / m_mag
                        cur_a = math.atan2(rvy, rvx)
                        tgt_a = math.atan2(ty_d, tx_d)
                        diff_a = (tgt_a - cur_a + math.pi) % (2.0 * math.pi) - math.pi
                        max_turn = 2.4 * dt
                        new_a = cur_a + max(-max_turn, min(max_turn, diff_a))
                        rvx, rvy = math.cos(new_a), math.sin(new_a)
                        self.rope_vec = (rvx, rvy)
                        self.rope_dir = 1.0 if rvx >= 0.0 else -1.0
                    if target is not None and target.role == "active" and target.outside_ring == self.outside_ring and target.state not in ("down", "floor_flat"):
                        dx_t, dy_t = target.x - self.x, target.y - self.y
                        d_t = math.hypot(dx_t, dy_t)
                        if 45.0 < d_t < 310.0:
                            dot_t = (dx_t * rvx + dy_t * rvy) / d_t
                            if dot_t > 0.72:
                                cur_a = math.atan2(rvy, rvx)
                                tgt_a = math.atan2(dy_t, dx_t)
                                diff_a = (tgt_a - cur_a + math.pi) % (2.0 * math.pi) - math.pi
                                assist = 2.2 * dt
                                new_a = cur_a + max(-assist, min(assist, diff_a))
                                rvx, rvy = math.cos(new_a), math.sin(new_a)
                                self.rope_vec = (rvx, rvy)
                                self.rope_dir = 1.0 if rvx >= 0.0 else -1.0
                spd = ROPE_RUN_SPEED * self.speed_mult * self.rope_speed_mult
                self.vx, self.vy = rvx * spd, rvy * spd
                self.set_facing_angle(math.atan2(rvy, rvx))
            else:
                self.vx = self.rope_dir * ROPE_RUN_SPEED * self.speed_mult
                self.vy = move_y * 116.0
                self.facing = "R" if self.rope_dir > 0 else "L"
            step_d = math.hypot(self.vx, self.vy) * dt
            self.anim_dist += step_d
            if not self.outside_ring:
                self.step_sfx_dist += step_d
                if self.step_sfx_dist >= 82.0:
                    self.step_sfx_dist -= 82.0
                    sfx.play("step_run", x=self.x)

        elif self.state == "rope_rebound":
            whipper = getattr(self, "whipped_by", None) if getattr(self, "whipped_run", False) else None
            whipper_valid = (
                whipper is not None
                and getattr(whipper, "role", "active") == "active"
                and getattr(whipper, "outside_ring", False) == self.outside_ring
            )
            if self.free_facing:
                rvx, rvy = self.rope_vec
                if not getattr(self, "whipped_run", False):
                    m_mag = math.hypot(move_x, move_y)
                    if m_mag > 0.25:
                        tx_d, ty_d = move_x / m_mag, move_y / m_mag
                        cur_a = math.atan2(rvy, rvx)
                        tgt_a = math.atan2(ty_d, tx_d)
                        diff_a = (tgt_a - cur_a + math.pi) % (2.0 * math.pi) - math.pi
                        max_turn = 2.4 * dt
                        new_a = cur_a + max(-max_turn, min(max_turn, diff_a))
                        rvx, rvy = math.cos(new_a), math.sin(new_a)
                        self.rope_vec = (rvx, rvy)
                        self.rope_dir = 1.0 if rvx >= 0.0 else -1.0
                elif whipper_valid:
                    # Whipped rebound returns smoothly back toward the wrestler who whipped them
                    dx_w, dy_w = whipper.x - self.x, whipper.y - self.y
                    d_w = math.hypot(dx_w, dy_w)
                    if d_w > 52.0:
                        ux_w, uy_w = dx_w / d_w, dy_w / d_w
                        if ux_w * rvx + uy_w * rvy > 0.35:
                            cur_a = math.atan2(rvy, rvx)
                            tgt_a = math.atan2(uy_w, ux_w)
                            diff_a = (tgt_a - cur_a + math.pi) % (2.0 * math.pi) - math.pi
                            max_turn = 3.5 * dt
                            new_a = cur_a + max(-max_turn, min(max_turn, diff_a))
                            rvx, rvy = math.cos(new_a), math.sin(new_a)
                            self.rope_vec = (rvx, rvy)
                            self.rope_dir = 1.0 if rvx >= 0.0 else -1.0
                # off the ropes no faster than he went in, coming up to speed over the first steps
                ramp = 0.90 + 0.10 * min(1.0, self.state_time / max(1e-3, _SS.SIM3D_REBOUND_RAMP))
                spd = min(ROPE_REBOUND_SPEED, ROPE_RUN_SPEED) * self.speed_mult * self.rope_speed_mult * ramp
                self.vx, self.vy = rvx * spd, rvy * spd
                self.set_facing_angle(math.atan2(rvy, rvx))
            else:
                self.vx = self.rope_dir * ROPE_REBOUND_SPEED * self.speed_mult
                if whipper_valid and (whipper.x - self.x) * self.rope_dir > 20.0:
                    self.vy = max(-138.0, min(138.0, (whipper.y - self.y) * 3.0))
                else:
                    self.vy = move_y * 138.0
                self.facing = "R" if self.rope_dir > 0 else "L"
            step_d = math.hypot(self.vx, self.vy) * dt
            self.anim_dist += step_d
            if not self.outside_ring:
                self.step_sfx_dist += step_d
                if self.step_sfx_dist >= 82.0:
                    self.step_sfx_dist -= 82.0
                    sfx.play("step_run", x=self.x)
            if self.state_time >= 1.12:
                self.start_state("idle")

        elif self.state == "punch":
            landed = bool(self.attack_has_hit or self.attack_hit_ids)
            punch_dur = strike_total_duration("punch", self.combo_step, self.attack_momentum, landed=landed)
            if self.attack_momentum and self.free_facing:
                # Carry real forward running momentum through Running Clothesline / Spear!
                rp = min(1.0, self.state_time / max(1e-4, punch_dur))
                fx, fy = self.forward()
                base_spd = 460.0 if self.strike_variant == "spear" else 415.0
                carry = base_spd * (1.0 if rp < 0.48 else max(0.12, 1.0 - (rp - 0.48) / 0.52))
                if self.attack_has_hit or self.attack_hit_ids:
                    carry *= 0.45                  # the hit takes his momentum: no running on through the body
                else:
                    carry = _SS.run_to_contact(self, carry, punch_dur)
                self.vx, self.vy = fx * carry, fy * carry
                if self.strike_variant == "spear":
                    self.z = 12.0 * math.sin(rp * math.pi) if rp < 0.65 else 0.0
                else:
                    self.z = 22.0 * math.sin(rp * math.pi) if rp < 0.80 else 0.0
            else:
                self.vx, self.vy = self._root_motion(manifest)
                if self.attack_momentum:
                    rp = min(1.0, self.state_time / max(1e-4, punch_dur))
                    self.z = 26.0 * math.sin(rp * math.pi) if rp < 0.85 else 0.0
            if self.state_time >= punch_dur:
                self.z = 0.0
                self.start_state("idle")

        elif self.state == "kick":
            landed = bool(self.attack_has_hit or self.attack_hit_ids)
            kick_dur = strike_total_duration("kick", self.combo_step, self.attack_momentum, landed=landed)
            if self.attack_momentum and self.free_facing:
                rp = min(1.0, self.state_time / max(1e-4, kick_dur))
                fx, fy = self.forward()
                carry = 410.0 * (1.0 if rp < 0.45 else max(0.10, 1.0 - (rp - 0.45) / 0.55))
                if not landed:
                    carry = _SS.run_to_contact(self, carry, kick_dur)
                self.vx, self.vy = fx * carry, fy * carry
                self.vz -= self._gravity(960.0) * dt
                self.z = max(0.0, self.z + self.vz * dt)
            else:
                if self.attack_momentum:
                    self.vz -= self._gravity(960.0) * dt
                    self.z = max(0.0, self.z + self.vz * dt)
                self.vx, self.vy = self._root_motion(manifest)
            if self.state_time >= kick_dur:
                self.z = self.vz = 0.0
                if self.attack_momentum and self.strike_variant == "dropkick_v2" and DROPKICK_BACK_BUMP_S > 0.0:
                    # WRC6.2: a running dropkick lands him flat on his back; he gets up from there (the
                    # 3D pose ended flat and then popped straight to standing)
                    self.attack_momentum = False
                    self.down_prone = False
                    self.down_duration = DROPKICK_BACK_BUMP_S
                    self.start_state("down")
                    self.dropkick_bump = True
                else:
                    self.start_state("idle")

        elif self.state == "stomp":
            self.vx = self.vy = 0.0
            stomp_dur = strike_total_duration("stomp", 0, False, landed=bool(self.attack_has_hit or self.attack_hit_ids))
            if self.state_time >= stomp_dur:
                self.start_state("idle")

        elif self.state == "elbow_drop":
            # RR 0x088 Leaping Elbow Drop (7f x 11): vertical arms-up leap -> elbow crash -> roll-up!
            ed_dur = strike_total_duration("elbow_drop", 0, False, landed=bool(self.attack_has_hit or self.attack_hit_ids))
            # WRC23.4: the leap is timed the same hit or miss (a landed hit's shorter total cut the fall
            # short: 38 px to the mat in one frame)
            ed_dur = max(ed_dur, 0.56 * strike_total_duration("elbow_drop", 0, False, landed=False) + 0.22)
            ep = min(1.0, self.state_time / max(1e-4, strike_total_duration("elbow_drop", 0, False, landed=False)))
            if ep < 0.56:
                self.z = 84.0 * math.sin((ep / 0.56) * math.pi)
                self.vx *= 0.94
                self.vy *= 0.94
            else:
                if self.z > 0.0:
                    self.z = 0.0
                    if not self.outside_ring:
                        ring.trigger_mat_bounce(55.0)
                self.vx *= 0.65
                self.vy *= 0.65
            if self.state_time >= ed_dur:
                self.z = 0.0
                self.start_state("idle")

        elif self.state == "knee_drop":
            # RR 0x08E Leaping Knee Drop (7f x 11): crisp hop -> knee drive -> stand!
            kd_dur = strike_total_duration("knee_drop", 0, False, landed=bool(self.attack_has_hit or self.attack_hit_ids))
            kd_dur = max(kd_dur, 0.46 * strike_total_duration("knee_drop", 0, False, landed=False) + 0.22)
            kp = min(1.0, self.state_time / max(1e-4, strike_total_duration("knee_drop", 0, False, landed=False)))
            if kp < 0.46:
                self.z = 44.0 * math.sin((kp / 0.46) * math.pi)
                self.vx *= 0.92
                self.vy *= 0.92
            else:
                self.z = 0.0
                self.vx *= 0.60
                self.vy *= 0.60
            if self.state_time >= kd_dur:
                self.z = 0.0
                self.start_state("idle")

        elif self.state == "leg_drop":
            # Pack 05 Move 21 Standing/Running Leg Drop (44t, peak z=46 at t=16..21, mat crash t=22 -> bounce 72.0!)
            ld_dur = strike_total_duration("leg_drop", 0, False, landed=bool(self.attack_has_hit or self.attack_hit_ids))
            tk_ld = self.state_time * 60.0
            if tk_ld < 22.0:
                self.z = 46.0 * math.sin((tk_ld / 22.0) * math.pi)
                self.vx *= 0.94
                self.vy *= 0.94
            else:
                if self.z > 0.0:
                    self.z = 0.0
                    if not self.outside_ring:
                        ring.trigger_mat_bounce(72.0)
                self.vx *= 0.62
                self.vy *= 0.62
            if self.state_time >= ld_dur:
                self.z = 0.0
                self.start_state("idle")

        elif self.state == "fist_drop":
            # Pack 05 Move 22 Bionic Elbow / Theatrical Fist Drop (46t, windup 0..14 -> leap 15..24 z=34 -> crash t=25!)
            fd_dur = strike_total_duration("fist_drop", 0, False, landed=bool(self.attack_has_hit or self.attack_hit_ids))
            tk_fd = self.state_time * 60.0
            if tk_fd < 15.0:
                self.z = 0.0
                self.vx *= 0.55
                self.vy *= 0.55
            elif tk_fd < 25.0:
                self.z = 34.0 * math.sin(((tk_fd - 15.0) / 10.0) * math.pi)
                self.vx *= 0.92
                self.vy *= 0.92
            else:
                if self.z > 0.0:
                    self.z = 0.0
                    if not self.outside_ring:
                        ring.trigger_mat_bounce(52.0)
                self.vx *= 0.58
                self.vy *= 0.58
            if self.state_time >= fd_dur:
                self.z = 0.0
                self.start_state("idle")

        elif self.state == "down_roll":
            # RR 0x050/0x052 Downed Mat Roll Dodge along Y depth lane!
            if self.mat_roll is not None:
                self.vx = self.vy = self.z = 0.0
                if mat_work.tick(self, dt):
                    keep = (self.down_roll_saved_t + self.state_time, self.down_duration, self.ground_stomps_taken,
                            self.wakeup_mash_saved, self.down_prone, self.mat_rolled, self.mat_over_asked)
                    self.start_state("down")
                    (self.state_time, self.down_duration, self.ground_stomps_taken, self.wakeup_mash_saved,
                     self.down_prone, self.mat_rolled, self.mat_over_asked) = keep
                self.clamp_to_ring(ring, sfx)
                return mat_impact
            self.vx = 0.0
            self.vy = self.down_roll_dir * 135.0
            self.z = 6.0 * math.sin(min(1.0, self.state_time / 0.36) * math.pi)
            if self.state_time >= 0.36:
                saved_t = self.down_roll_saved_t + 0.36
                saved_dur = self.down_duration
                saved_stomps = self.ground_stomps_taken
                self.z = 0.0
                self.vy = 0.0
                self.start_state("down")
                self.state_time = saved_t
                self.down_duration = saved_dur
                self.ground_stomps_taken = saved_stomps

        elif self.state == "hit":
            self.vx *= 0.83
            self.vy *= 0.83
            if self.state_time >= self.hit_stun_dur:
                self.gut_hit = False
                self.start_state("idle")

        elif self.state == "fall":
            self.vz -= self._gravity(1180.0) * dt
            self.z += self.vz * dt
            self.vx *= 0.96
            self.vy *= 0.94
            if self.z <= 0.0:
                self.vx *= 0.30
                self.vy *= 0.30
                self.down_duration = self.compute_down_duration()
                self.start_state("down")
                self.z = 3.0
                self.vz = 155.0
                self.mat_squash_timer = 0.12
                if hasattr(sfx, "impact_weight"):      # WRC10.2: layered by his weight
                    sfx.impact_weight = str(getattr(self, "weight_class", "heavy"))
                sfx.play("mat" if self.outside_ring else "slam", x=self.x)
                if not self.outside_ring:
                    ring.trigger_mat_bounce(100.0)
                mat_impact = True

        elif self.state == "down":
            drag_down = 0.955 if (self.z > 0.0 or self.vz > 0.0) else 0.82
            self.vx *= drag_down
            self.vy *= drag_down
            if self.z > 0.0 or self.vz != 0.0:
                prev_vz = self.vz
                self.vz -= self._gravity(920.0) * dt
                self.z = max(0.0, self.z + self.vz * dt)
                if self.z == 0.0:
                    if prev_vz < -150.0:
                        sfx.play("bounce", x=self.x)
                    self.vz = 0.0
            # RR 0x050/0x052 Downed Roll Dodge: Up/Down while downed evades incoming Elbow/Knee Drops!
            # 3D sim style: the last stretch of a knockdown is spent sitting up (its own move set).
            on_mat = mat_work.on(self)
            if on_mat:
                mat_work.tick(self, dt)
            if self.free_facing:
                window = sim_seated_window(self.down_duration)
                late = self.z == 0.0 and self.state_time >= self.down_duration - window
                if on_mat and late and not self.mat_over_asked:
                    # WRC47: he sits up, or he rolls onto his front and pushes himself up from there
                    self.mat_over_asked = True
                    if not self.down_prone and self.mat_roll is None and mat_work.turns_over(self):
                        mat_work.start_roll(self, mat_work.side_for(self, 0.0, 0.0), min(mat_work.ROLL_OVER_S, window), False)
                self.sim_seated = late and not (on_mat and (self.down_prone or self.mat_roll is not None))
                self.mat_sat += dt if self.sim_seated else 0.0
            stick = math.hypot(move_x, move_y) if on_mat else abs(move_y)
            if self.z == 0.0 and self.state_time >= 0.22 and stick > 0.55 and self.down_roll_cd <= 0.0 and not self.sim_seated \
                    and self.mat_roll is None:
                self.trigger_down_roll(move_y, sfx, move_x)
            elif self.state_time >= self.down_duration and self.mat_roll is None:
                self.start_state("getup")

        elif self.state == "getup":
            self.vx *= 0.80
            self.vy *= 0.80
            if self.z > 0.0 or self.vz != 0.0:
                self.vz -= self._gravity(980.0) * dt
                self.z = max(0.0, self.z + self.vz * dt)
                if self.z == 0.0:
                    self.vz = 0.0
            # Damage-tiered selling: battered superstars push up visibly heavier off the mat!
            getup_dur = 0.58 if self.damage >= 75.0 else (0.52 if self.damage >= 60.0 else 0.46)
            if self.free_facing:
                getup_dur = sim_getup_duration(self)       # 3D sim style: selling scales with wear
            self.getup_dur = getup_dur
            if mat_work.on(self):
                mat_work.rise(self, dt)
            if self.state_time >= getup_dur:
                self.z = self.vz = 0.0
                self.wakeup_guard = 0.55
                groggy, self.groggy_on_rise = float(getattr(self, "groggy_on_rise", 0.0)), 0.0
                if groggy > 0.0 and self.is_sim3d and not self.outside_ring:
                    self.dizzy_timer = groggy          # WRC23.4: up, but not all there yet
                    self.start_state("dizzy")
                else:
                    self.start_state("idle")

        self.x += self.vx * dt
        self.y += self.vy * dt
        self.clamp_to_ring(ring, sfx)
        if self.facing != self._prev_facing:
            if self.state in ("idle", "walk", "run", "block", "rope_run", "rope_rebound") and self.z <= 2.0:
                self.turn_pivot_timer = 0.052
                self._turn_dust_pending = True
            self._prev_facing = self.facing
        return mat_impact

    def clamp_to_ring(self, ring: WrestlingRing, sfx: SoundBank) -> None:
        if self.state == "ring_cross":
            return                                   # WRC45: between the ropes: the way through owns his place
        if self.outside_ring:
            self.x, self.y = ring.clamp_ringside(self.x, self.y)
            return
        if self.ring_zone in ("apron_l", "apron_r"):
            self.y = max(ring.min_y + 12.0, min(ring.max_y - 12.0, self.y))
            self.x = ring.apron_x_at_y(self.ring_zone, self.y)
            self.vx = 0.0
            return

        # An Irish-whipped wrestler only bounces off ONE rope: if they reach another rope during
        # rope_rebound (e.g. after passing the whipper), stop cleanly inside the ring instead of bouncing again.
        # WRC39: a CPU running the ropes on its own stops at the third: against a man standing still by a corner it
        # could curve past him from rope to rope for the rest of the match.
        if self.state == "rope_rebound" and not ring.steel_cage and (
                getattr(self, "whipped_run", False) or (self.control == "CPU" and self.__dict__.get("rope_bounces", 0) >= 2)):
            cy = max(ring.min_y, min(ring.max_y, self.y))
            lo_x, hi_x = ring.bounds_at_y(cy)
            if self.x < lo_x or self.x > hi_x or self.y < ring.min_y or self.y > ring.max_y:
                self.y = cy
                self.x = max(lo_x, min(hi_x, self.x))
                self.vx = 0.0
                self.vy = 0.0
                self.start_state("idle")
                return

        if self.free_facing and self.state in ("rope_run", "rope_rebound") and not ring.steel_cage:
            if self._free_rope_contact(ring, sfx):
                return
        if self.free_facing and self.state == "rope_brace" and getattr(self, "rope_contact_pos", None) is not None:
            return                                   # sunk into the ropes: the brace owns the position

        # Airborne Top-Rope / Apron / Cage Dives moving INWARD over the ropes must NEVER have vx/vy killed on frame 1!
        is_inward_dive = (self.state == "dive" and self.z > 12.0)

        # Unified Steel Cage Collision: equal normal-speed policy across all 4 walls, single corner episode,
        # no walking damage, no tangential-slide damage, and cooldown/separation re-arm against spam or throw double-charge!
        if ring.steel_cage:
            from env_collision import resolve_cage_boundary_impact
            resolve_cage_boundary_impact(self, ring, sfx, is_inward_dive=is_inward_dive)
            return

        if self.y < ring.min_y and not (is_inward_dive and self.vy > 0.0):
            self.y = ring.min_y
            if abs(self.vy) > 90:
                ring.trigger_rope_bounce("top", 20.0, world_x=self.x)
                sfx.play("rope", x=self.x, volume=0.68)
            self.vy = 0.0
        elif self.y > ring.max_y and not (is_inward_dive and self.vy < 0.0):
            self.y = ring.max_y
            if abs(self.vy) > 90:
                ring.trigger_rope_bounce("bottom", 20.0, world_x=self.x)
                sfx.play("rope", x=self.x, volume=0.68)
            self.vy = 0.0

        min_x, max_x = ring.bounds_at_y(self.y)
        if self.x < min_x and not (is_inward_dive and self.vx > 0.0):
            self.x = min_x
            if self.state in ("rope_run", "rope_rebound") and self.rope_dir < 0:
                ring.trigger_rope_bounce("left", 52.0, world_y=self.y)
                sfx.play("rope", x=self.x)
                # Corner Whip Crash -> slumped corner_stun against turnbuckle pads!
                if self.state == "rope_run" and (self.y <= ring.min_y + 38.0 or self.y >= ring.max_y - 38.0):
                    self.damage = min(100.0, self.damage + self.sim_dmg_scale * (4.0))
                    self.corner_stun_timer = 2.4
                    self.corner_stun_hits = 0
                    self.facing = "R"
                    self.start_state("corner_stun")
                    sfx.play("corner_crash", x=self.x)
                else:
                    self.rope_dir = 1.0
                    self.facing = "R"
                    self.rope_brace_timer = 0.18
                    self.start_state("rope_brace")
            else:
                if self.state == "fall" and abs(self.vx) >= 175.0 and self.damage >= 64.0:
                    self.rumble_rope_crash_side = "left"
                if abs(self.vx) > 130:
                    ring.trigger_rope_bounce("left", 24.0, world_y=self.y)
                    sfx.play("rope", x=self.x)
                self.vx = 0.0
        elif self.x > max_x and not (is_inward_dive and self.vx < 0.0):
            self.x = max_x
            if self.state in ("rope_run", "rope_rebound") and self.rope_dir > 0:
                ring.trigger_rope_bounce("right", 52.0, world_y=self.y)
                sfx.play("rope", x=self.x)
                if self.state == "rope_run" and (self.y <= ring.min_y + 38.0 or self.y >= ring.max_y - 38.0):
                    self.damage = min(100.0, self.damage + self.sim_dmg_scale * (4.0))
                    self.corner_stun_timer = 2.4
                    self.corner_stun_hits = 0
                    self.facing = "L"
                    self.start_state("corner_stun")
                    sfx.play("corner_crash", x=self.x)
                else:
                    self.rope_dir = -1.0
                    self.facing = "L"
                    self.rope_brace_timer = 0.18
                    self.start_state("rope_brace")
            else:
                if self.state == "fall" and abs(self.vx) >= 175.0 and self.damage >= 64.0:
                    self.rumble_rope_crash_side = "right"
                if abs(self.vx) > 130:
                    ring.trigger_rope_bounce("right", 24.0, world_y=self.y)
                    sfx.play("rope", x=self.x)
                self.vx = 0.0

    def _free_rope_contact(self, ring: WrestlingRing, sfx: SoundBank) -> bool:
        """Free facing: a rope run meets any of the four sides. Brace and rebound along the
        reflected direction, or slump into the turnbuckle when the run ends in a corner."""
        lo_x, hi_x = ring.bounds_at_y(self.y)
        rvx, rvy = self.rope_vec
        side = ""
        inward = (0.0, 0.0)
        # At the rope line counts as contact (WRC2.4): in Hell in a Cell something else clamps the runner
        # to exactly the line, so a strict "past the line" test never fired and both men ran in place forever
        eps = 0.5
        if self.x <= lo_x + eps and rvx < -0.3:
            side, rvx, inward = "left", -rvx, (1.0, 0.0)
        elif self.x >= hi_x - eps and rvx > 0.3:
            side, rvx, inward = "right", -rvx, (-1.0, 0.0)
        elif self.y <= ring.min_y + eps and rvy < -0.3:
            side, rvy, inward = "top", -rvy, (0.0, 1.0)
        elif self.y >= ring.max_y - eps and rvy > 0.3:
            side, rvy, inward = "bottom", -rvy, (0.0, -1.0)
        if not side:
            return False
        self.x = max(lo_x, min(hi_x, self.x))
        self.y = max(ring.min_y, min(ring.max_y, self.y))
        ring.trigger_rope_bounce(side, 52.0, world_x=self.x, world_y=self.y)
        sfx.play("rope", x=self.x)
        # Irish Whip rebound: aim straight back toward the wrestler who whipped them (instead of a billiard reflection)
        if getattr(self, "whipped_run", False):
            whipper = getattr(self, "whipped_by", None)
            if (
                whipper is not None
                and getattr(whipper, "role", "active") == "active"
                and getattr(whipper, "outside_ring", False) == self.outside_ring
            ):
                dx_w, dy_w = whipper.x - self.x, whipper.y - self.y
                d_w = math.hypot(dx_w, dy_w)
                if d_w > 1e-3:
                    ux_w, uy_w = dx_w / d_w, dy_w / d_w
                    if ux_w * inward[0] + uy_w * inward[1] >= 0.25:
                        rvx, rvy = ux_w, uy_w
        self.rope_vec = (rvx, rvy)
        self.rope_dir = 1.0 if rvx >= 0.0 else -1.0
        self.vx = self.vy = 0.0
        if self.state == "rope_run" and ring.nearest_corner(self.x, self.y) is not None:
            self.damage = min(100.0, self.damage + self.sim_dmg_scale * (4.0))
            self.corner_stun_timer = 2.4
            self.corner_stun_hits = 0
            self.set_facing_angle(math.atan2(rvy, rvx))
            self.start_state("corner_stun")
            sfx.play("corner_crash", x=self.x)
        else:
            self.rope_contact_side = side
            self.rope_contact_pos = (float(self.x), float(self.y))
            self.rope_brace_dur = 0.22
            self.rope_brace_timer = self.rope_brace_dur
            in_ang = float(self.facing_angle)
            out_ang = math.atan2(rvy, rvx)
            diff_ang = (out_ang - in_ang + math.pi) % (2.0 * math.pi) - math.pi
            if abs(abs(diff_ang) - math.pi) < 0.08:
                # Deterministic shoulder pivot direction on head-on 180-deg rope hit (no oscillation!)
                diff_ang = math.pi if (rvy >= 0.0) else -math.pi
            self.rope_in_angle = in_ang
            self.rope_out_angle = out_ang
            self.rope_pivot_delta = diff_ang
            self.rope_contact_seq = int(getattr(self, "rope_contact_seq", 0)) + 1
            self.start_state("rope_brace")
        return True

    def _strike_anim_progress(self) -> tuple[float, float, float]:
        """Return normalized strike progress and frame-synced active impact window (p_now, p_lo, p_hi)."""
        _, p_now, p_lo, p_hi = strike_interval_info(self)
        return p_now, p_lo, p_hi

    def query_attack_contact(self, other: "Wrestler", allow_busy_breakup: bool = False) -> tuple[str, bool, bool, float, int]:
        """Pure read-only continuous 3D swept contact query using pose-anchored hitboxes & hurtboxes.
        Returns (hit_kind, heavy, is_sweep, toi, priority_tier) without mutating actor state."""
        if (
            self.attack_has_hit
            or id(other) in self.attack_hit_ids
            or other.team_id == self.team_id
            or other.role != "active"
            or other.state == "ring_cross"
            or self.outside_ring != other.outside_ring
            or getattr(self, "ring_zone", "ring") != getattr(other, "ring_zone", "ring")
        ):
            return "", False, False, 1.0, 0

        atk_layer = get_collision_layer(self)
        is_breakable = can_interrupt_busy(atk_layer, other.state, allow_busy_breakup)

        # Build start/end swept boxes; guard against non-physical teleports (>64px/tick)
        if math.hypot(self.x - self.prev_x, self.y - self.prev_y) <= 64.0 and abs(self.z - self.prev_z) <= 64.0:
            a_pos0 = (self.prev_x, self.prev_y, self.prev_z)
        else:
            a_pos0 = (self.x, self.y, self.z)
        a_pos1 = (self.x, self.y, self.z)

        if math.hypot(other.x - other.prev_x, other.y - other.prev_y) <= 64.0 and abs(other.z - other.prev_z) <= 64.0:
            b_pos0 = (other.prev_x, other.prev_y, other.prev_z)
        else:
            b_pos0 = (other.x, other.y, other.z)
        b_pos1 = (other.x, other.y, other.z)

        hb1, heavy, is_sweep, prio = get_active_strike_hitbox(self, pos_xyz=a_pos1, prev_state_time=self.prev_state_time)
        if hb1 is None:
            return "", False, False, 1.0, 0
        hb0, _, _, _ = get_active_strike_hitbox(self, pos_xyz=a_pos0, prev_state_time=self.prev_state_time)
        if hb0 is None:
            hb0 = hb1

        hurt0 = get_hurtbox(other, pos_xyz=b_pos0)
        hurt1 = get_hurtbox(other, pos_xyz=b_pos1)

        hit, toi = swept_box3d_overlap(hb0, hb1, hurt0, hurt1)
        if not hit:
            return "", False, False, 1.0, 0

        if self.state == "dive":
            if is_breakable:
                return "breakup", True, True, toi, prio
            if other.is_standing() or other.state == "down":
                return "strike", True, True, toi, prio
            return "", False, False, 1.0, 0

        if self.state == "stomp":
            if is_breakable:
                return "breakup", False, False, toi, prio
            if other.state == "down":
                return "stomp", False, False, toi, prio
            return "", False, False, 1.0, 0

        if self.state in ("elbow_drop", "knee_drop", "leg_drop", "fist_drop"):
            if is_breakable:
                return "breakup", heavy, False, toi, prio
            if other.state == "down":
                return "ground_drop", heavy, False, toi, prio
            return "", False, False, 1.0, 0

        if is_breakable:
            return "breakup", heavy, is_sweep, toi, prio
        if can_be_struck(other):
            return "strike", heavy, is_sweep, toi, prio
        return "", False, False, 1.0, 0

    def check_attack_hit(
        self,
        other: "Wrestler",
        allow_busy_breakup: bool = False,
        precomputed: tuple[str, bool, bool] | None = None,
    ) -> tuple[str, bool]:
        if precomputed is not None:
            hk, heavy, is_sweep = precomputed
        else:
            hk, heavy, is_sweep, _, _ = self.query_attack_contact(other, allow_busy_breakup=allow_busy_breakup)
        if not hk:
            return "", False
        if hk == "strike" and is_sweep:
            self.attack_hit_ids.add(id(other))
        elif hk == "breakup" and self.state == "dive":
            self.attack_hit_ids.add(id(other))
        else:
            self.attack_has_hit = True
        return hk, heavy

    def current_frame(self) -> tuple[pygame.Surface, int]:
        manifest = resolve_action_manifest(self)
        dyn_angle: int = self.pose_angle
        fallback_keys = manifest.fallback_keys
        if self.pose_override is not None:
            anim_key = self.pose_override
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("hit", "idle"))
        elif self.state == "punch" and self.strike_variant in ("chop", "chop_corner") and "chop_contact" in self.anims:
            # Pack 01 Knife-Edge Chest Chop native frames (windup -> swing -> contact/corner -> follow -> idle)
            p_ch = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_ch < 0.25:
                anim_key = "chop_windup"
            elif p_ch < 0.38:
                anim_key = "chop_swing"
            elif p_ch < 0.62:
                anim_key = "chop_corner_pin" if (self.strike_variant == "chop_corner" and "chop_corner_pin" in self.anims) else "chop_contact"
            elif p_ch < 0.85:
                anim_key = "chop_follow"
            else:
                anim_key = "idle"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("punch", "idle"))
        elif self.state == "punch" and self.attack_momentum and self.strike_variant in ("lariat", "lariat_heavy") and "lariat_extend" in self.anims:
            # Pack 01 Running Clothesline / Lariat native frames (prep -> extend/heavy_drive -> follow -> brake)
            p_la = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_la < 0.20:
                anim_key = "lariat_prep"
            elif p_la < 0.56:
                anim_key = "lariat_heavy_drive" if (self.strike_variant == "lariat_heavy" and "lariat_heavy_drive" in self.anims) else "lariat_extend"
            elif p_la < 0.78:
                anim_key = "lariat_follow"
            else:
                anim_key = "lariat_brake"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("clothesline", "punch", "idle"))
        elif self.state == "kick" and self.strike_variant in ("big_boot", "big_boot_running") and "bigboot_extend" in self.anims:
            # Pack 02 Standing / Running Big Boot native frames (chamber -> extend -> hold -> land)
            p_bb = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_bb < 0.22:
                anim_key = "bigboot_chamber_alt" if (self.strike_variant == "big_boot_running" and "bigboot_chamber_alt" in self.anims) else "bigboot_chamber"
            elif p_bb < 0.56:
                anim_key = "bigboot_extend"
            elif p_bb < 0.74:
                anim_key = "bigboot_hold"
            else:
                anim_key = "bigboot_land"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("kick", "idle"))
        elif self.state == "kick" and self.strike_variant == "dropkick_v2" and "dk_extend_1" in self.anims:
            # Pack 02 Flying Dropkick v2 native frames (launch -> extend 1/2 -> apex hold -> land back -> roll up)
            p_dk2 = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_dk2 < 0.16:
                anim_key = "dk_launch"
            elif p_dk2 < 0.28:
                anim_key = "dk_extend_1"
            elif p_dk2 < 0.44:
                anim_key = "dk_extend_2"
            elif p_dk2 < 0.56:
                anim_key = "dk_apex_hold" if "dk_apex_hold" in self.anims else "dk_extend_2"
            elif p_dk2 < 0.76:
                anim_key = "dk_land_back"
            else:
                anim_key = "dk_roll_up"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("dropkick", "kick", "idle"))
        elif self.state == "kick" and self.strike_variant == "shblock" and "shblock_drive" in self.anims:
            # Pack 02 Shoulder Block / Body Block native frames (tuck -> drive -> brake)
            p_sb = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_sb < 0.22:
                anim_key = "shblock_tuck"
            elif p_sb < 0.62:
                anim_key = "shblock_drive"
            else:
                anim_key = "shblock_brake"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("clothesline", "idle"))
        elif self.state == "corner_stun" and self.hit_reaction_variant == "corner_chop" and "vic_corner_recoil" in self.anims:
            anim_key = "vic_corner_recoil"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("corner_stun", "hit", "idle"))
        elif self.state == "hit" and self.hit_reaction_variant == "chest_chop" and "vic_chest_recoil" in self.anims:
            p_hr = min(1.0, self.state_time / max(0.18, self.hit_stun_dur))
            anim_key = "vic_chest_recoil" if p_hr < 0.45 else ("vic_chest_clutch" if "vic_chest_clutch" in self.anims else "vic_chest_recoil")
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("hit", "idle"))
        elif self.state == "hit" and self.hit_reaction_variant == "shblock_rebound" and "shblock_rebound_stagger" in self.anims:
            anim_key = "shblock_rebound_stagger"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("hit", "idle"))
        elif self.state == "hit" and self.hit_reaction_variant == "shblock_chest" and "vic_chest_impact" in self.anims:
            anim_key = "vic_chest_impact"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("gut_hit", "hit", "idle"))
        elif self.state == "fall" and self.hit_reaction_variant == "boot_jaw" and "vic_boot_jaw" in self.anims:
            anim_key = "vic_boot_jaw" if self.vz > 160.0 else ("vic_boot_flyback" if (self.vz > -60.0 and "vic_boot_flyback" in self.anims) else "fall")
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("fall", "hit", "idle"))
        elif self.state == "fall" and self.hit_reaction_variant == "dk_blast" and "vic_chest_blast" in self.anims:
            anim_key = "vic_chest_blast" if self.vz > 120.0 else ("vic_dk_crumple" if (self.vz > -60.0 and "vic_dk_crumple" in self.anims) else "fall")
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("fall", "hit", "idle"))
        elif self.state == "fall" and self.hit_reaction_variant == "shblock_rebound" and "shblock_rebound_stagger" in self.anims:
            anim_key = "shblock_rebound_stagger"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("fall", "hit", "idle"))
        elif self.state == "fall" and self.hit_reaction_variant in ("lariat_flip", "lariat_spin") and "vic_lariat_whip" in self.anims:
            if self.vz > 140.0:
                anim_key = "vic_lariat_whip"
            elif self.vz > -60.0:
                anim_key = "vic_lariat_spin" if (self.hit_reaction_variant == "lariat_spin" and "vic_lariat_spin" in self.anims) else "vic_lariat_flip"
            else:
                anim_key = "vic_mat_bounce" if "vic_mat_bounce" in self.anims else "fall"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("fall", "hit", "idle"))
        elif self.state in ("ladder_climb", "cage_climb"):
            step_z = 13.0 if self.state == "ladder_climb" else 14.0
            anim_key = "climb_l" if int(self.z / step_z) % 2 == 0 else "climb_r"
            fallback_keys = ("lift", "grapple", "idle")
        elif self.state == "ladder_top":
            anim_key = "climb_belt_reach" if "climb_belt_reach" in self.anims else "lift"
            fallback_keys = ("lift", "taunt", "idle")
        elif self.state == "top_rope" and self.corner_climb_t > 0.0:
            anim_key = "climb_l" if int(self.corner_climb_t * 14.0) % 2 == 0 else "climb_r"
            fallback_keys = ("getup", "lift", "idle")
        elif self.state == "cage_top":
            anim_key = "top_rope_ready" if "top_rope_ready" in self.anims else "cage_perch"
            fallback_keys = ("getup", "idle")
        elif self.state == "cage_door":
            anim_key = "pin_cover"
            fallback_keys = ("getup", "idle")
        elif self.state == "dive":
            # RR 0x060 Turnbuckle / Cage / Ladder Flying Dive + Pack 06 Crossbody & Frog Splash native poses!
            if self.dive_variant == "crossbody" and "xbody_soar" in self.anims:
                anim_key = "xbody_launch" if self.vz > 130.0 else ("xbody_soar" if self.vz > -110.0 else "xbody_impact")
                fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("dive_apex", "idle"))
            elif self.dive_variant == "frog_splash" and "frog_tuck" in self.anims:
                if self.vz > 150.0:
                    anim_key = "frog_launch"
                elif self.vz > 20.0:
                    anim_key = "frog_tuck"
                elif self.vz > -90.0:
                    anim_key = "frog_apex_spread" if "frog_apex_spread" in self.anims else "frog_tuck"
                else:
                    anim_key = "frog_extend" if "frog_extend" in self.anims else "frog_impact"
                fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("dive_apex", "idle"))
            elif self.vz > 120.0 and "dive_launch" in self.anims:
                anim_key = "dive_launch"
            elif self.vz > -90.0 and "dive_apex" in self.anims:
                anim_key = "dive_apex"
            elif "dive_drop" in self.anims:
                anim_key = "dive_drop"
            else:
                pitch = max(240.0, min(315.0, 275.0 + (self.vz / 265.0) * 45.0))
                anim_key = "hit"
                dyn_angle = (int(round(pitch / 15.0)) * 15) % 360
        elif self.state == "elbow_drop":
            # RR 0x088 Leaping Elbow Drop (dedicated elbow_jump -> elbow_dive -> elbow_impact -> getup!)
            p_ed = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_ed < 0.22:
                anim_key = "elbow_jump" if "elbow_jump" in self.anims else "overhead_hold"
            elif p_ed < 0.62:
                anim_key = "elbow_dive" if "elbow_dive" in self.anims else "dive_apex"
            elif p_ed < 0.80:
                anim_key = "elbow_impact" if "elbow_impact" in self.anims else "down"
            else:
                anim_key = "getup"
        elif self.state == "knee_drop":
            # RR 0x08E Leaping Knee Drop (dedicated scoop -> knee_drop_tuck -> knee_drop_land -> getup!)
            p_kd = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_kd < 0.16:
                anim_key = "scoop_crouch"
            elif p_kd < 0.54:
                anim_key = "knee_drop_tuck" if "knee_drop_tuck" in self.anims else "stomp_down"
            elif p_kd < 0.80:
                anim_key = "knee_drop_land" if "knee_drop_land" in self.anims else "piledriver_sit"
            else:
                anim_key = "getup"
        elif self.state == "leg_drop":
            # Pack 05 Move 21 Standing/Running Leg Drop (44t native Pack 05 frames with graceful fallback!)
            tk_ld = self.state_time * 60.0
            if tk_ld < 8.0:
                anim_key = "legdrop_run_hop"
            elif tk_ld < 16.0:
                anim_key = "legdrop_jump"
            elif tk_ld < 22.0:
                anim_key = "legdrop_apex"
            elif tk_ld < 27.0:
                anim_key = "legdrop_land"
            elif tk_ld < 34.0:
                anim_key = "legdrop_sit_bounce"
            elif tk_ld < 41.0:
                anim_key = "getup_push"
            else:
                anim_key = "idle"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("getup", "idle"))
        elif self.state == "fist_drop":
            # Pack 05 Move 22 Bionic Elbow / Theatrical Fist Drop (46t native Pack 05 frames with graceful fallback!)
            tk_fd = self.state_time * 60.0
            if tk_fd < 8.0:
                anim_key = "fdrop_taunt_shake"
            elif tk_fd < 15.0:
                anim_key = "fdrop_windup"
            elif tk_fd < 25.0:
                anim_key = "fdrop_leap"
            elif tk_fd < 30.0:
                anim_key = "fdrop_impact"
            elif tk_fd < 37.0:
                anim_key = "fdrop_kneel_follow"
            elif tk_fd < 43.0:
                anim_key = "getup_rise"
            else:
                anim_key = "idle"
            fallback_keys = PACK_V2_POSE_FALLBACKS.get(anim_key, ("getup", "idle"))
        elif self.state == "down_roll":
            # RR 0x050/0x052 Downed Roll Dodge (4-frame smooth horizontal mat roll!)
            cel = int(self.state_time / 0.09) % 4
            if "roll_tuck" in self.anims and "roll_belly" in self.anims:
                anim_key = ("down", "roll_tuck", "roll_belly", "roll_recover")[cel]
            else:
                anim_key = ("down", "vic_mat_bounce", "fall", "down")[cel]
        elif self.state == "kick" and self.attack_momentum and can_use_dropkick(self.weight_class) and "dropkick" in self.anims:
            # RR 0x092 Flying Dropkick: launch -> extended horizontal double-boot -> flat crash -> roll-up!
            p_dk = min(1.0, self.state_time / max(1e-4, manifest.duration))
            if p_dk < 0.14:
                anim_key = "kick"
            elif p_dk <= 0.60:
                anim_key = "dropkick"
            elif p_dk <= 0.80:
                anim_key = "down"
                fallback_keys = ("piledriver_sit", "idle")
            else:
                anim_key = "getup"
                fallback_keys = ("piledriver_sit", "idle")
        elif self.state == "fall":
            # Use dedicated hand-drawn back-tumble 'fall' pose when available (fallback to rotated hit only if missing).
            if "fall" in self.anims:
                anim_key = "fall"
                fallback_keys = ("hit", "down", "idle")
            else:
                anim_key = "hit"
                ang_f = max(15.0, min(90.0, (320.0 - self.vz) * 0.145))
                dyn_angle = (int(round(ang_f / 15.0)) * 15) % 360
        elif self.state == "down" and self.down_prone:
            if self.z > 2.5 and "cg_vic_f5_impact" in self.anims:
                anim_key = "cg_vic_f5_impact"
                fallback_keys = ("cg_vic_f5_prone", "roll_belly", "down", "idle")
            else:
                anim_key = "cg_vic_f5_prone" if "cg_vic_f5_prone" in self.anims else ("roll_belly" if "roll_belly" in self.anims else "down")
                fallback_keys = ("roll_belly", "down", "idle")
        elif self.state == "down" and self.z > 2.5 and "vic_mat_bounce" in self.anims:
            anim_key = "vic_mat_bounce"
            fallback_keys = ("down", "idle")
        else:
            anim_key = manifest.anim_key
            # Prefer native optional angles16 poses when loaded; otherwise avoid squished-paper vertical walk!
            if (
                self.turn_pivot_timer > 0.015
                and "turn_pivot" in self.anims
                and self.state in ("idle", "walk", "run", "block")
            ):
                anim_key = "turn_pivot"
                fallback_keys = ("idle",)
            elif (
                self.state == "walk"
                and self.walking_backward
                and self.walk_depth_dir == 0
                and "walk_back" in self.anims
            ):
                anim_key = "walk_back"
                fallback_keys = ("walk", "idle")
            elif (
                self.state == "block"
                and "guard_step" in self.anims
                and math.hypot(self.vx, self.vy) > 18.0
            ):
                anim_key = "guard_step"
                fallback_keys = ("block", "idle")
            elif anim_key in ("walk_toward", "walk_away") and "walk_back" not in self.anims:
                # Full-width natural stride + 3D perspective/spotlight depth instead of horizontal paper squish!
                anim_key = "walk"
                fallback_keys = ("idle",)

        if anim_key == "cage_perch":
            gframes = self.anims.get("getup", self.anims.get("idle", {})).get(self.facing, [])
            if gframes:
                self.last_anim_fallback_used = False
                return gframes[min(2, len(gframes) - 1)]

        # Resolve frame count for chosen key so manifest Anticipation -> Active Hold -> Recovery maps cleanly!
        entry = self.anims.get(anim_key)
        fl = entry.get(self.facing) if entry else None
        n = len(fl) if fl else 1
        if anim_key == "grapple_tug":
            idx = max(0, min(n - 1, self.tug_idx))
        elif anim_key == "turn_pivot":
            tp = max(0.0, min(0.999, 1.0 - (self.turn_pivot_timer / 0.052)))
            idx = max(0, min(n - 1, int(tp * n)))
        elif anim_key == "guard_step":
            fdir_g = 1.0 if self.facing == "R" else -1.0
            idx = 1 if (self.vx * fdir_g < -10.0 and n > 1) else 0
        else:
            dur_ov = max(0.18, self.hit_stun_dur) if self.state == "hit" else None
            idx = eval_action_frame_index(
                manifest,
                self.state_time,
                n,
                anim_time=self.anim_time,
                anim_dist=self.anim_dist,
                duration_override=dur_ov,
                tug_idx=self.tug_idx,
                impact_hold_active=(self.impact_hold_timer > 0.0),
            )

        surf, fx, _, used_fb = resolve_frame_with_fallback(
            self.anims,
            anim_key,
            self.facing,
            frame_idx=idx,
            dyn_angle=dyn_angle,
            fallback_keys=fallback_keys,
        )
        self.last_anim_fallback_used = used_fb
        return surf, fx

    def draw_32(
        self,
        surf: pygame.Surface,
        mat_oy: float = 0.0,
        ring_tag_col: tuple[int, int, int] | None = None,
        is_p1_target: bool = False,
        is_locked_target: bool = False,
        depth_scale: float = 1.0,
        interp_alpha: float = 1.0,
        rim_color: tuple[int, int, int] = (232, 238, 250),
        occlusion_dim: float = 0.0,
        effects_enabled: bool = True,
        weapon_props_32: dict[str, pygame.Surface] | None = None,
    ) -> None:
        if self.state == "paired" or self.role == "eliminated":
            return

        rx, ry, rz = self.render_xyz(interp_alpha)
        oy = 0.0 if self.outside_ring else mat_oy
        sx = int(rx * 0.5)
        sy = int((ry + oy) * 0.5)
        sz = int(rz * 0.5)

        base_frame, foot_x = self.current_frame()
        air_scale = max(0.46, 1.0 - rz / 270.0)
        is_flat = (
            self.state in ("down", "down_roll", "pin_vic", "sub_vic")
            or self.pose_override in ("down", "cg_vic_f5_prone", "cg_vic_f5_impact")
        )

        # 1. 3D Projected Pose Silhouette Ground Shadow (directional overhead arena rig cast + airborne offset!)
        shear_b = compute_shadow_shear_bucket(rx, ry)
        pose_sh, sh_pad = get_pose_shadow_32(base_frame, depth_scale, shear_b, air_scale=air_scale, is_flat=is_flat)
        sh_foot_x = int(round(foot_x * depth_scale * (0.94 if is_flat else 0.92) * air_scale))
        sh_air_ox = int(round(shear_b * rz * 0.055))
        sh_air_oy = -int(round(rz * 0.035))
        surf.blit(
            pose_sh,
            (
                sx - sh_foot_x - sh_pad + sh_air_ox + int(self.draw_offset_x * 0.45),
                sy - pose_sh.get_height() + 4 + sh_air_oy,
            ),
        )

        # 2. Grounded Tight Dual-Boot Contact Ambient Occlusion (anchors weight solidly to canvas!)
        sw = max(10, int((66 if is_flat else 42) * air_scale * depth_scale))
        sh = max(5, int((12 if is_flat else 9) * air_scale * depth_scale))
        flat_or_air = bool(is_flat or rz > 10.0)
        sh_key = (sw, sh, flat_or_air)
        shadow = _SHADOW_CACHE.get(sh_key)
        if shadow is None:
            shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (8, 10, 18, 62), (0, 0, sw, sh))
            if flat_or_air:
                pygame.draw.ellipse(shadow, (6, 8, 16, 102), (3, 2, max(2, sw - 6), max(2, sh - 4)))
            else:
                pad_w = max(5, int(sw * 0.30))
                pad_h = max(3, int(sh * 0.56))
                py_s = max(1, (sh - pad_h) // 2)
                pygame.draw.ellipse(shadow, (6, 8, 14, 148), (3, py_s, pad_w, pad_h))
                pygame.draw.ellipse(shadow, (6, 8, 14, 148), (sw - pad_w - 3, py_s, pad_w, pad_h))
            if len(_SHADOW_CACHE) < 256:
                _SHADOW_CACHE[sh_key] = shadow
        surf.blit(shadow, (sx - sw // 2 + sh_air_ox // 2, sy - sh // 2))

        # Subtle multi-man / Hot Tag / Manual Target Lock floor ring
        if self.hot_tag_timer > 0.0:
            pulse = 2 + (int(self.anim_time * 12.0) % 2)
            pygame.draw.ellipse(surf, (255, 224, 64), (sx - 26 - pulse, sy - 7, 52 + pulse * 2, 15), 2)
        elif ring_tag_col is not None:
            pygame.draw.ellipse(surf, ring_tag_col, (sx - 24, sy - 6, 48, 13), 2)
        elif is_locked_target:
            pulse = int(self.anim_time * 10.0) % 2
            pygame.draw.ellipse(surf, (255, 86, 72), (sx - 25 - pulse, sy - 6, 50 + pulse * 2, 13), 2)
            pygame.draw.polygon(surf, (255, 224, 72), [(sx, sy + 9), (sx - 4, sy + 14), (sx + 4, sy + 14)])
        elif is_p1_target:
            pygame.draw.ellipse(surf, (238, 68, 68), (sx - 22, sy - 5, 44, 11), 1)

        # 3. Matched 3/4 Perspective Scale + Altitude Foreshortening + Snappy 3-Frame Turn Pivot + Mat Squash!
        alt_boost = round((1.0 + min(0.08, max(0.0, rz) * 0.00055)) * 50.0) / 50.0
        pivot_sx = 1.0
        if self.turn_pivot_timer > 0.0 and "turn_pivot" not in self.anims:
            tp = max(0.0, min(1.0, 1.0 - (self.turn_pivot_timer / 0.052)))
            pivot_sx = 0.78 + 0.22 * abs(tp * 2.0 - 1.0)
        sx_sc = depth_scale * alt_boost * pivot_sx * (1.08 if self.mat_squash_timer > 0.0 else 1.0)
        sy_sc = depth_scale * alt_boost * (0.90 if self.mat_squash_timer > 0.0 else 1.0)
        fw = max(4, int(round(base_frame.get_width() * sx_sc)))
        fh = max(4, int(round(base_frame.get_height() * sy_sc)))
        foot_x = int(round(foot_x * sx_sc))

        # 4. Crisp 32-Bit Arena Spotlight Shading + 1px Directional Rim Light + Inter-Wrestler Occlusion!
        if effects_enabled:
            lb, rd = compute_arena_light_params(rx, ry, rz, outside_ring=self.outside_ring, occlusion_dim=occlusion_dim)
            frame = get_lit_sprite_32(base_frame, fw, fh, lb, rd, rim_color)
        elif abs(sx_sc - 1.0) > 0.015 or abs(sy_sc - 1.0) > 0.015:
            frame = pygame.transform.scale(base_frame, (fw, fh))
        else:
            frame = base_frame

        if self.hit_flash > 0.0:
            flashed = frame.copy()
            flashed.fill((110, 102, 76, 0), special_flags=pygame.BLEND_RGB_ADD)
            frame = flashed

        if self.state == "celebrate":
            bob_px = -2 if int(self.anim_time * 6.0) % 2 == 0 else 0
        elif self.state == "idle" and self.damage >= 65.0:
            # Damage-tiered heavy-breathing chest heave in the closing stretch!
            bob_px = 1 if int(self.anim_time * 2.4) % 2 == 0 else 0
        else:
            bob_px = 0
        ang_norm = self.pose_angle % 360
        is_air_tumble = (self.state == "dive") or (self.state == "fall" and "fall" not in self.anims)
        use_foot_anchor = (not is_air_tumble) and (ang_norm == 0)
        eff_half = int(round(self.half_h32 * sy_sc))
        if not use_foot_anchor:
            # Exact anatomical center-of-gravity pivot (0.0px vertical pop across the entire 0..360 deg circle!)
            dx = sx - frame.get_width() // 2 + int(self.draw_offset_x * 0.5)
            dy = sy - frame.get_height() // 2 - eff_half + 4 - sz + int(self.draw_offset_y * 0.5)
        else:
            dx = sx - foot_x + int(self.draw_offset_x * 0.5)
            dy = sy - frame.get_height() + 4 - sz + bob_px + int(self.draw_offset_y * 0.5)
        surf.blit(frame, (dx, dy))

        # Spinning Gold Arcade Daze Stars above Dizzy / Corner-Stunned Wrestlers!
        if self.state in ("dizzy", "corner_stun"):
            for k in range(3):
                ang = self.anim_time * 7.0 + k * (math.tau / 3.0)
                stx = sx + int(math.cos(ang) * 14 * depth_scale)
                sty = dy - 3 + int(math.sin(ang) * 4)
                pygame.draw.circle(surf, (16, 18, 24), (stx, sty), 3)
                pygame.draw.circle(surf, (255, 226, 72), (stx, sty), 2)

        if self.state == "block":
            f = 1 if self.facing == "R" else -1
            gx = sx + int(f * 22 * depth_scale)
            gy = sy - int(54 * depth_scale)
            shield = _SHIELD_CACHE.get(f)
            if shield is None:
                shield = pygame.Surface((24, 52), pygame.SRCALPHA)
                rect = pygame.Rect(2, 2, 20, 48)
                sa, ea = (-1.1, 1.1) if f > 0 else (math.pi - 1.1, math.pi + 1.1)
                pygame.draw.arc(shield, (80, 196, 255, 195), rect, sa, ea, 3)
                pygame.draw.arc(shield, (224, 248, 255, 220), rect.inflate(-4, -6), sa, ea, 2)
                _SHIELD_CACHE[f] = shield
            surf.blit(shield, (gx - 12, gy - 26))

        if self.has_chair or self.weapon_kind == "chair":
            f = 1 if self.facing == "R" else -1
            swing_oy = -16 if (self.state == "punch" and self.state_time < 0.10) else (6 if self.state == "punch" else 0)
            cx = sx + int(f * (24 if self.state == "punch" else 17) * depth_scale)
            cy = sy - int(52 * depth_scale) - sz + swing_oy
            prop_ch = weapon_props_32.get("chair_held") if weapon_props_32 else None
            if prop_ch is not None:
                ang = (14 if (self.state == "punch" and self.state_time < 0.10) else (-24 if self.state == "punch" else 0)) * f
                spr = _get_held_weapon_sprite_32(prop_ch, self.facing, depth_scale, ang)
                surf.blit(spr, (cx - spr.get_width() // 2, cy - spr.get_height() // 2))
            else:
                pygame.draw.rect(surf, (16, 16, 22), (cx - 9, cy - 13, 18, 24))
                pygame.draw.rect(surf, (132, 144, 162), (cx - 8, cy - 12, 16, 22))
                pygame.draw.rect(surf, (56, 62, 74), (cx - 5, cy - 7, 10, 7))
                pygame.draw.line(surf, (224, 232, 244), (cx - 7, cy - 11), (cx + 7, cy - 11), 1)
        elif self.weapon_kind == "kendo_stick":
            f = 1 if self.facing == "R" else -1
            swing = (self.state == "punch")
            hx = sx + int(f * 14 * depth_scale)
            hy = sy - int(48 * depth_scale) - sz
            prop_ks = weapon_props_32.get("kendo_held") if weapon_props_32 else None
            if prop_ks is not None:
                ang = (14 if (swing and self.state_time < 0.08) else (-28 if swing else 0)) * f
                spr = _get_held_weapon_sprite_32(prop_ks, self.facing, depth_scale, ang)
                cx = hx + int(f * (16 if swing else 10) * depth_scale)
                cy = hy + (2 if (swing and self.state_time >= 0.08) else -8)
                surf.blit(spr, (cx - spr.get_width() // 2, cy - spr.get_height() // 2))
            else:
                tip_x = hx + int(f * (34 if swing else 20) * depth_scale)
                tip_y = hy + (6 if (swing and self.state_time >= 0.08) else -20)
                pygame.draw.line(surf, (16, 14, 10), (hx, hy), (tip_x, tip_y), 5)
                pygame.draw.line(surf, (222, 182, 102), (hx, hy), (tip_x, tip_y), 3)
                pygame.draw.line(surf, (250, 228, 156), (hx, hy - 1), (tip_x, tip_y - 1), 1)
                pygame.draw.line(surf, (38, 42, 52), (hx, hy), (hx + int(f * 8), hy - 4), 3)
        elif self.weapon_kind == "bell_hammer":
            f = 1 if self.facing == "R" else -1
            swing = (self.state == "punch")
            hx = sx + int(f * (22 if swing else 16) * depth_scale)
            hy = sy - int(50 * depth_scale) - sz + (6 if swing else -6)
            prop_bh = weapon_props_32.get("bell_hammer_held") if weapon_props_32 else None
            if prop_bh is not None:
                ang = (16 if (swing and self.state_time < 0.08) else (-34 if swing else 0)) * f
                spr = _get_held_weapon_sprite_32(prop_bh, self.facing, depth_scale, ang)
                surf.blit(spr, (hx - spr.get_width() // 2, hy - spr.get_height() // 2))
            else:
                pygame.draw.line(surf, (96, 60, 26), (hx - f * 6, hy + 8), (hx + f * 6, hy - 8), 3)
                pygame.draw.rect(surf, (16, 14, 10), (hx + f * 2 - 6, hy - 14, 12, 10), border_radius=2)
                pygame.draw.rect(surf, (242, 198, 46), (hx + f * 2 - 5, hy - 13, 10, 8), border_radius=2)
                pygame.draw.line(surf, (255, 246, 168), (hx + f * 2 - 4, hy - 12), (hx + f * 2 + 4, hy - 12), 1)

    def draw_arm_wrap_32(self, surf: pygame.Surface, mat_oy: float = 0.0, depth_scale: float = 1.0, interp_alpha: float = 1.0) -> None:
        """Genesis $8000 Interleaved Limb Pass: overlays ONLY this wrestler's reaching forearm/hand
        ON TOP of the interlocked opponent's torso/shoulder so bodies genuinely wrap around each other!"""
        if self.pose_angle % 360 != 0 or self.role == "eliminated":
            return
        if self.pose_override == "grapple_tug" and "grapple_tug_wrap" in self.anims:
            wframes = self.anims["grapple_tug_wrap"][self.facing]
            frame, foot_x = wframes[max(0, min(len(wframes) - 1, self.tug_idx))]
        elif (
            self.state == "grapple"
            or self.pose_override in ("grapple", "grapple_reach", "grapple_lock", "grapple_drive", "grapple_resist", "grapple_hold_dom")
        ) and "grapple_arm_wrap" in self.anims:
            frame, foot_x = self.anims["grapple_arm_wrap"][self.facing][0]
        else:
            return
        if abs(depth_scale - 1.0) > 0.015:
            fw = max(4, int(round(frame.get_width() * depth_scale)))
            fh = max(4, int(round(frame.get_height() * depth_scale)))
            frame = pygame.transform.scale(frame, (fw, fh))
            foot_x = int(round(foot_x * depth_scale))
        rx, ry, rz = self.render_xyz(interp_alpha)
        oy = 0.0 if self.outside_ring else mat_oy
        sx = int(rx * 0.5)
        sy = int((ry + oy) * 0.5)
        sz = int(rz * 0.5)
        dx = sx - foot_x + int(self.draw_offset_x * 0.5)
        dy = sy - frame.get_height() + 4 - sz + int(self.draw_offset_y * 0.5)
        surf.blit(frame, (dx, dy))


def active_enemies(actor: Wrestler, wrestlers: list[Wrestler]) -> list[Wrestler]:
    return [w for w in wrestlers if w is not actor and w.role == "active" and w.team_id != actor.team_id]


def get_partner(actor: Wrestler, wrestlers: list[Wrestler]) -> Wrestler | None:
    for w in wrestlers:
        if w is not actor and w.team_id == actor.team_id:
            return w
    return None


def near_own_tag_corner(actor: Wrestler) -> bool:
    if actor.outside_ring or actor.role != "active" or not actor.is_legal:
        return False
    cx, cy = TAG_CORNER_IN.get(actor.team_id, (294.0, 278.0))
    return math.hypot(actor.x - cx, actor.y - cy) <= 138.0


DROPKICK_BACK_BUMP_S = 0.35      # WRC6.2: seconds flat on his back after his own running dropkick


def execute_tag(
    outgoing: Wrestler,
    partner: Wrestler,
    tag_control_mode: str,
    match: MatchManager,
    sfx: SoundBank,
    crowd_fx: ArenaCrowdFX,
    callouts: list[FloatingCallout],
    sparks: list[HitSpark] | None = None,
    waves: list[Shockwave] | None = None,
) -> bool:
    """Slap hands in your team's corner to swap Legal Man & Apron Partner (with HOT TAG surge in Red Zone!)."""
    if not outgoing.is_legal or partner.role != "apron" or outgoing.tag_cooldown > 0.0:
        return False
    if match.is_busy(outgoing) or not outgoing.can_act():
        return False
    hot = outgoing.damage >= 70.0
    ax, ay, afac = TAG_APRON_POS[outgoing.team_id]
    ix, iy = TAG_CORNER_IN[partner.team_id]

    was_at = (outgoing.x, outgoing.y)
    outgoing.is_legal = False
    outgoing.role = "apron"
    outgoing.outside_ring = False
    outgoing.x, outgoing.y, outgoing.z = ax, ay, 0.0
    outgoing.vx = outgoing.vy = outgoing.vz = 0.0
    outgoing.facing = afac
    if getattr(outgoing, "free_facing", False):
        outgoing.set_facing_angle(0.0 if afac == "R" else math.pi)
    outgoing.start_state("idle")
    outgoing.snapshot_prev()
    outgoing.tag_cooldown = 1.6

    partner.is_legal = True
    partner.role = "active"
    partner.outside_ring = False
    if getattr(partner, "free_facing", False):
        # WRC45: he steps in through the ropes while the other goes out beside him
        _tag_out(outgoing, was_at)
        ring_cross.step_in(partner, 1.25)
    else:
        partner.x, partner.y, partner.z = ix, iy, 22.0
        partner.vz = 145.0
        partner.vx = (215.0 if partner.team_id == 0 else -215.0)
    partner.facing = "R" if partner.team_id == 0 else "L"
    if getattr(partner, "free_facing", False):
        partner.set_facing_angle(0.0 if partner.team_id == 0 else math.pi)
    else:
        partner.start_state("idle")
    partner.snapshot_prev()
    partner.tag_cooldown = 1.6
    partner.wakeup_guard = 0.55

    # Visible corner hand-slap spark & shockwave!
    slap_x = (ax + ix) * 0.5
    slap_y = (ay + iy) * 0.5 - 52.0
    if sparks is not None:
        sparks.append(HitSpark(slap_x, slap_y, heavy=hot))
    if waves is not None:
        waves.append(Shockwave(ix, iy, heavy=hot))

    if tag_control_mode == "1P_CPU" and outgoing.team_id == 0:
        outgoing.control, partner.control = "CPU", "P1"
    elif tag_control_mode == "2P_VS":
        if outgoing.team_id == 0:
            outgoing.control, partner.control = "CPU", "P1"
        else:
            outgoing.control, partner.control = "CPU", "P2"

    if hot:
        partner.hot_tag_timer = 5.5
        partner.stamina = 100.0
        partner.add_momentum(25.0)
        sfx.play("hot_tag", x=partner.x)
        sfx.play_crowd_pop(1.0)
        crowd_fx.trigger_pop(1.0)
        if getattr(match, "commentary", None) is not None:
            match.commentary.trigger("hot_tag", a=partner.name, priority=80, crowd_fx=crowd_fx, a_align=getattr(partner, "alignment", "face"))
        match.flash_banner(f"HOT TAG!!  {partner.name} IS ON FIRE!!", 1.35)
        callouts.append(FloatingCallout("HOT TAG!!", partner.x, partner.y - 132.0, (255, 224, 64)))
    else:
        sfx.play("tag_slap", x=partner.x)
        sfx.play_crowd_pop(0.45)
        crowd_fx.trigger_pop(0.45)
        match.flash_banner(f"TAG MADE!  {partner.name} IS LEGAL!", 0.95)
        callouts.append(FloatingCallout("TAG IN!", partner.x, partner.y - 122.0, (112, 244, 152)))
    return True


RUN_IN_RATE = 1.45              # WRC45: a man after a save hurries through the ropes


def _tag_out(w, was_at) -> None:
    """Drawn only: his place is already on the apron. He goes out further along than his partner comes in."""
    here = (w.x, w.y)
    w.x, w.y = was_at
    x, y, _ = _SS.to_inches(*here)
    ring_cross.begin(w, "left" if x < 0 else "right", y - math.copysign(56.0, y), False, "step", hold=False, rate=1.12, stay=True)
    w.x, w.y = here


def try_corner_double_team(
    actor: Wrestler,
    wrestlers: list[Wrestler],
    match: MatchManager,
    ring: WrestlingRing,
    sfx: SoundBank,
    sparks: list[HitSpark],
    waves: list[Shockwave],
    dusts: list[DustPuff],
    crowd_fx: ArenaCrowdFX,
    callouts: list[FloatingCallout],
) -> bool:
    """When an enemy is trapped near YOUR team's corner with your partner on the apron, smash them with a DOUBLE TEAM!"""
    if not ring.tag_team or not actor.is_legal or actor.outside_ring or not actor.can_act():
        return False
    partner = get_partner(actor, wrestlers)
    if partner is None or partner.role != "apron":
        return False
    cx, cy = TAG_CORNER_IN[actor.team_id]
    for e in active_enemies(actor, wrestlers):
        if match.is_busy(e) or e.outside_ring or not e.is_standing():
            continue
        if math.hypot(e.x - cx, e.y - cy) <= 132.0 and math.hypot(e.x - actor.x, e.y - actor.y) <= 152.0:
            actor.facing = "R" if e.x >= actor.x else "L"
            actor.start_state("punch")
            actor.attack_has_hit = True
            partner.start_state("punch")
            push = 1.0 if actor.team_id == 0 else -1.0
            e.damage = min(100.0, e.damage + e.sim_dmg_scale * (9.5 * actor.power_mult))
            e.hit_flash = 0.16
            e.since_hit_timer = 0.0
            e.start_state("fall")
            e.vx = push * 340.0
            e.vy = 65.0
            e.vz = 320.0
            actor.add_momentum(12.0)
            spawn_slam_fx(sparks, waves, dusts, e.x, e.y, heavy=True)
            ring.trigger_mat_bounce(95.0)
            sfx.play("slam_heavy", x=e.x)
            sfx.play_crowd_pop(0.85)
            crowd_fx.trigger_pop(0.85)
            match.flash_banner(f"DOUBLE TEAM!  {actor.name} & {partner.name}!!", 1.15)
            callouts.append(FloatingCallout("DOUBLE TEAM!!", e.x, e.y - 132.0, (255, 214, 72)))
            return True
    return False


def resolve_target(actor: Wrestler, wrestlers: list[Wrestler], match: MatchManager, stick_x: float = 0.0, stick_y: float = 0.0) -> Wrestler | None:
    return resolve_common_target(actor, wrestlers, match, stick_x=stick_x, stick_y=stick_y)


def cycle_target(actor: Wrestler, wrestlers: list[Wrestler]) -> Wrestler | None:
    return cycle_manual_target(actor, wrestlers)


def read_gamepad_axes(joy: pygame.joystick.Joystick, deadzone: float = 0.22) -> tuple[float, float, bool]:
    return read_gamepad_axes_clean(joy, deadzone=deadzone)


def update_ai(
    ai: Wrestler,
    wrestlers: list[Wrestler],
    match: MatchManager,
    ring: WrestlingRing,
    dt: float,
    sfx: SoundBank,
    ladder: LadderProp | None = None,
    belt: ChampionshipBelt | None = None,
    rumble: RumbleManager | None = None,
    rng: random.Random | None = None,
    difficulty: str = "NORMAL",
) -> tuple[float, float, bool]:
    """Backwards-compatible standalone AI wrapper delegating to Phase 5 `ai_brain.decide_ai`."""
    dec = decide_ai(
        ai, wrestlers, match, ring, dt,
        difficulty=difficulty, ladder=ladder, belt=belt, rumble=rumble,
        tag_corner_in=TAG_CORNER_IN, rng=rng,
    )
    if dec.btn:
        if dec.btn == "A":
            if ai.state == "down":
                ai.mash_wakeup()
            elif ai.state == "top_rope":
                ai.trigger_dive(sfx, target=ai.target)
            else:
                ai.trigger_punch(sfx)
        elif dec.btn == "B":
            if ai.target is not None and ai.near_downed(ai.target):
                if abs(dec.stick_x) > 0.35 or abs(dec.stick_y) > 0.35:
                    ai.trigger_knee_drop(ai.target, sfx)
                else:
                    ai.trigger_stomp(ai.target, sfx)
            else:
                ai.trigger_kick(sfx)
        elif dec.btn == "X" and ai.target is not None:
            if ai.near_downed(ai.target):
                match.try_pin(ai, ai.target, sfx)
            else:
                match.try_grapple(ai, ai.target, sfx)
        elif dec.btn == "Y":
            if ai.target is not None and ai.near_downed(ai.target):
                ai.trigger_elbow_drop(ai.target, sfx)
            else:
                ai.trigger_rope_or_corner(dec.stick_x, ring, sfx, stick_y=dec.stick_y)
        elif dec.btn == "FIN" and ai.target is not None:
            match.try_finisher(ai, ai.target, sfx)
        elif dec.btn == "TAUNT":
            ai.trigger_taunt(sfx)
    return dec.move_x, dec.move_y, dec.blocking


def _blit_hint(screen: pygame.Surface, text: str, col, fnt: pygame.font.Font, y: int, left: bool = False) -> None:
    """Control-hint strip: cached angled dark plate with red wedge (one blit per frame)."""
    plate = build_text_plate(text, fnt, col, THEME["accent"], alpha=196, height=22, pad_x=10, max_w=WINDOW_W - 80)
    x = 12 if left else WINDOW_W // 2 - plate.get_width() // 2
    screen.blit(plate, (x, min(WINDOW_H - plate.get_height() - 2, y - 2)))


def _draw_outlined_text(surf: pygame.Surface, font: pygame.font.Font, text: str, x: int, y: int, color: tuple[int, int, int] = (248, 248, 252)) -> int:
    """Crisp 1993 WWF Royal Rumble arcade pixel-outlined floating HUD lettering (zero heavy background boxes!)."""
    sh = font.render(text, True, (10, 12, 18))
    fg = font.render(text, True, color)
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (2, 2)):
        surf.blit(sh, (x + ox, y + oy))
    surf.blit(fg, (x, y))
    return fg.get_width()


def _draw_energy_bar(surf: pygame.Surface, bx: int, ey: int, ew: int, eh: int, damage: float, segs: int = 12) -> None:
    """Authentic 1993 WWF Royal Rumble rounded silver-beveled continuous gradient health bar (Red -> Yellow -> Green)."""
    rad = max(4, eh // 2)
    pygame.draw.rect(surf, (10, 12, 16), (bx - 4, ey - 4, ew + 8, eh + 8), border_radius=rad + 4)
    pygame.draw.rect(surf, (226, 232, 242), (bx - 2, ey - 2, ew + 4, eh + 4), border_radius=rad + 2)
    pygame.draw.rect(surf, (108, 114, 128), (bx - 2, ey + eh // 2, ew + 4, eh // 2 + 2), border_radius=rad + 1)
    pygame.draw.rect(surf, (14, 16, 22), (bx, ey, ew, eh), border_radius=rad)
    energy = max(0.0, 100.0 - damage)
    fill_w = int(round(ew * (energy / 100.0)))
    if fill_w > 2:
        # Smooth continuous horizontal retro arcade gradient (Deep Red -> Orange -> Gold -> Vivid Green)
        bar_surf = pygame.Surface((ew, eh), pygame.SRCALPHA)
        for px in range(fill_w):
            t = px / float(max(1, ew - 1))
            if t < 0.35:
                u = t / 0.35
                c = (232, int(36 + 112 * u), int(34 + 6 * u))
            elif t < 0.68:
                u = (t - 0.35) / 0.33
                c = (int(232 + 12 * u), int(148 + 74 * u), int(40 + 8 * u))
            else:
                u = (t - 0.68) / 0.32
                c = (int(244 - 200 * u), int(222 - 4 * u), int(48 + 14 * u))
            pygame.draw.line(bar_surf, c, (px, 1), (px, eh - 2))
            # Crisp glossy top specular highlight & bottom shade inside the pill!
            hi = (min(255, c[0] + 62), min(255, c[1] + 62), min(255, c[2] + 62))
            dk = (max(0, c[0] - 58), max(0, c[1] - 58), max(0, c[2] - 58))
            pygame.draw.line(bar_surf, hi, (px, 1), (px, max(1, eh // 4)))
            pygame.draw.line(bar_surf, dk, (px, eh - max(2, eh // 4)), (px, eh - 2))
        mask = pygame.Surface((ew, eh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, ew, eh), border_radius=rad)
        bar_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(bar_surf, (bx, ey))


def _draw_fighter_hud_block(
    surf: pygame.Surface,
    w: Wrestler,
    bx: int,
    by: int,
    ew: int,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    right_align: bool = False,
    show_ctrl: bool = False,
) -> None:
    """Clean floating WWF Royal Rumble fighter HUD block (Outlined Name + Gradient Bar + Slim Momentum + Spirit)."""
    ctrl_tag = f"[{w.control}] " if (show_ctrl and w.control != "CPU") else ""
    name_s = f"{ctrl_tag}{w.name}"[:20]
    name_col = (255, 232, 92) if w.hot_tag_timer > 0.0 else (248, 250, 255)
    nw = font.size(name_s)[0]
    nx = (bx + ew - nw) if right_align else bx
    _draw_outlined_text(surf, font, name_s, nx, by, name_col)

    ey = by + 20
    eh = 14
    _draw_energy_bar(surf, bx, ey, ew, eh, w.damage)

    # Slim metallic-framed momentum bar + Spirit diamond directly underneath
    my = ey + eh + 5
    mom_w = ew - 48
    mx = (bx + 48) if right_align else bx
    pygame.draw.rect(surf, (10, 12, 16), (mx - 2, my - 1, mom_w + 4, 7), border_radius=3)
    m_col = (255, 224, 64) if w.momentum >= 100.0 else w.color
    mw = int(mom_w * (w.momentum / 100.0))
    if mw > 0:
        pygame.draw.rect(surf, m_col, (mx, my, mw, 5), border_radius=2)

    sp_col = (255, 226, 76) if w.fighting_spirit > 0 else (72, 78, 92)
    dcx = (bx + 8) if right_align else (bx + ew - 38)
    dcy = my + 2
    pygame.draw.polygon(surf, (10, 12, 16), [(dcx, dcy - 5), (dcx + 5, dcy), (dcx, dcy + 5), (dcx - 5, dcy)])
    pygame.draw.polygon(surf, sp_col, [(dcx, dcy - 4), (dcx + 4, dcy), (dcx, dcy + 4), (dcx - 4, dcy)])
    _draw_outlined_text(surf, small_font, "SP", dcx + 7, my - 4, sp_col)

    if w.momentum >= 100.0:
        fin_s = f"FINISHER (RB/F): {w.finisher_name}"
        fw = small_font.size(fin_s)[0]
        fx = (bx + ew - fw) if right_align else bx
        _draw_outlined_text(surf, small_font, fin_s, fx, my + 8, (255, 232, 86))


def draw_hud(
    surf: pygame.Surface,
    wrestlers: list[Wrestler],
    mini_heads: dict[str, pygame.Surface],
    elapsed: float,
    match_mode: str,
    gauntlet_streak: int,
    ringout_count: int,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    ring_theme: str = "CLASSIC WWF",
    hud_mode: str = "CLASSIC",
    career_banner: str = "",
    ladder=None,
    belt=None,
    rumble=None,
    event_banner: str = "",
    rules=None,
    falls_score: dict[int, int] | None = None,
    iron_man_overtime: bool = False,
) -> None:
    """Mode-aware PPV Broadcast HUD delegating to hud_renderer.draw_match_hud (backwards-compatible signature)."""
    draw_match_hud(
        surf,
        wrestlers,
        mini_heads,
        elapsed,
        match_mode,
        gauntlet_streak,
        ringout_count,
        font,
        small_font,
        ring_theme=ring_theme,
        hud_mode=hud_mode,
        career_banner=career_banner,
        ladder=ladder,
        belt=belt,
        rumble=rumble,
        near_tag_fn=near_own_tag_corner,
        event_banner=event_banner,
        rules=rules,
        falls_score=falls_score,
        iron_man_overtime=iron_man_overtime,
    )


def _spawn_formation(count: int) -> list[tuple[float, float, str]]:
    if count <= 2:
        return [(475.0, 385.0, "R"), (805.0, 385.0, "L")]
    if count == 3:
        return [(425.0, 395.0, "R"), (855.0, 395.0, "L"), (640.0, 290.0, "L")]
    if count == 4:
        return [(425.0, 305.0, "R"), (855.0, 305.0, "L"), (425.0, 445.0, "R"), (855.0, 445.0, "L")]
    return [
        (395.0, 292.0, "R"), (640.0, 285.0, "L"), (885.0, 292.0, "L"),
        (395.0, 442.0, "R"), (640.0, 450.0, "R"), (885.0, 442.0, "L"),
    ][:count]


class MatchSimulation:
    """Decoupled Deterministic 60 Hz Wrestling Simulation Core (Phase 1).

    Owns the FixedStepClock (60 Hz + bounded catch-up + pause/focus), SimRNGHub (gameplay vs cosmetic),
    tick-stamped EdgeInputQueue, InputBindings, all actors/props, and Training mode telemetry.
    Visual rendering reads interpolated positions without ever mutating simulation state.
    """

    TRAINING_MODES: tuple[str, ...] = ("STATIONARY", "GUARD", "CPU")

    def __init__(
        self,
        assets_dir: str,
        root_dir: str | None = None,
        seed: int = 42,
        solo_anims: dict[str, dict] | None = None,
        paired_anims: dict | None = None,
        ref_anims: dict | None = None,
        load_assets: bool = True,
        fixed_seed: int | None = None,
    ) -> None:
        self.assets_dir = assets_dir
        self.root_dir = root_dir if root_dir is not None else os.path.dirname(assets_dir)
        self.load_assets = load_assets
        self.fixed_seed = fixed_seed
        self.solo_anims: dict[str, dict] = solo_anims if solo_anims is not None else {}
        self.paired_anims: dict = paired_anims if paired_anims is not None else {}
        self.ref_anims: dict | None = ref_anims

        self.clock = FixedStepClock()
        self.rng_hub = SimRNGHub(seed)
        self.edge_queue = EdgeInputQueue()
        try:
            from controls3d import controls_path as _cp     # WRC15: controls.json in the user data folder
            _ctl = _cp()
        except Exception:
            _ctl = os.path.join(self.root_dir, "controls.json")
        self.bindings = InputBindings(_ctl)

        self.ring = WrestlingRing(assets_dir=assets_dir if load_assets else None)
        self.telemetry = MatchTelemetry()
        self.match = MatchManager(self.paired_anims, rng=self.rng_hub.sim, telemetry=self.telemetry)
        self.commentary = CommentaryEngine(rng=self.rng_hub.fx)
        self.atmosphere = ArenaAtmosphereController(rng=self.rng_hub.fx)
        self.match.commentary = self.commentary
        self.match.atmosphere = self.atmosphere
        self.custom_legends = None
        self.ref = Referee(self.ref_anims)
        self.crowd_fx = ArenaCrowdFX()
        self.camera = DynamicCamera(WINDOW_W, WINDOW_H)
        self.ladder = LadderProp()
        self.belt = ChampionshipBelt()
        self.rumble = RumbleManager(rng=self.rng_hub.sim)
        self.pair_contacts = PairContactTracker(threshold=0.18)
        self.debug_collision: bool = False
        self.camera_mode: str = "ARCADE"  # "ARCADE" (dynamic zoom) vs "WIDE" (classic 1.0x), toggleable via F10
        self.hud_mode: str = "CLASSIC"    # "CLASSIC" (WWF Royal Rumble clean) vs "ALL" (6-card strip), toggleable via F11
        self.show_hints: bool = True      # Bottom control hints toggleable via H
        self._chord_recent: dict[str, tuple[str, int, float]] = {}
        self.reduced_motion: bool = bool(self.bindings.reduced_motion)
        self.effects_enabled: bool = bool(self.bindings.effects_enabled)
        self.ai_difficulty: str = normalize_difficulty(self.bindings.ai_difficulty)
        self.grapple_loadout_mode: str = "CLASSIC"
        self.instant_replay_enabled: bool = True
        self.rules: MatchRules = MatchRules()
        self.match.ai_difficulty = self.ai_difficulty
        self.match.grapple_loadout_mode = self.grapple_loadout_mode
        self.match.rules = self.rules
        self.crowd_fx.reduced_motion = self.reduced_motion
        self.impact_log: list[dict] = []

        self.last_roster_ids: list[str] = playable_ids(["bret", "owen"])
        self.p2_is_human: bool = False
        self.tag_control_mode: str = "1P_CPU"
        self.match_mode: str = "SINGLES"
        self.ring_theme: str = "CLASSIC WWF"
        self.sim_style: str = CLASSIC
        self.grapple_mode: str = "MASH"
        self.rumble_entry: str = "#1 IRONMAN"
        self.rumble_interval: str = "20s FAST"
        self.rumble_humans: list[str] = []
        self.held_extra: dict[str, tuple[float, float, bool]] = {}   # P3 / P4 held stick & guard (WRC22)
        self.gauntlet_streak: int = 0
        self.career_meta: dict | None = None
        self.tournament_meta: dict | None = None
        self.ppv_meta: dict | None = None
        self.booking_meta: dict | None = None
        self.last_match_rating: MatchRatingResult | None = None
        self.training_dummy_mode: str = "STATIONARY"
        self.training_damage_preset_idx: int = 0
        self.match_elapsed: float = 0.0

        self.wrestlers: list[Wrestler] = []
        self.sparks: list[HitSpark] = []
        self.waves: list[Shockwave] = []
        self.trails: list[MotionTrail] = []
        self.smears: list[StrikeSmear] = []
        self.sweats: list[SweatDrop] = []
        self.dusts: list[DustPuff] = []
        self.mat_ripples: list[MatRipple] = []
        self.callouts: list[FloatingCallout] = []
        self.trail_tick: float = 0.0
        self.hit_stop: float = 0.0
        self.shake_timer: float = 0.0
        self.shake_mag: float = 0.0

    def apply_impact_feedback(
        self,
        preset_key: str,
        *,
        sim_tick: int | None = None,
        outside_ring: bool = False,
        actors: tuple | list | None = None,
        multi_man: bool = False,
    ) -> None:
        """Apply synchronized tunable impact feedback (hit-stop, shake, crowd pop, mat bounce) on contact tick."""
        preset = IMPACT_PRESETS.get(preset_key)
        if preset is None:
            return
        if preset.hit_stop > 0.0:
            if multi_man and actors and preset_key not in ("throw_finisher", "table_break"):
                for w_act in actors:
                    if w_act is not None and hasattr(w_act, "local_hit_stop"):
                        w_act.local_hit_stop = max(w_act.local_hit_stop, preset.hit_stop)
            else:
                self.hit_stop = max(self.hit_stop, preset.hit_stop)
        if preset.shake_timer > 0.0:
            self.shake_timer = max(self.shake_timer, preset.shake_timer)
            self.shake_mag = max(self.shake_mag, preset.shake_mag)
        if preset.crowd_pop > 0.0:
            self.crowd_fx.trigger_pop(preset.crowd_pop)
        if preset.mat_bounce > 0.0 and not outside_ring:
            self.ring.trigger_mat_bounce(preset.mat_bounce)
        self.impact_log.append({
            "tick": self.clock.tick if sim_tick is None else int(sim_tick),
            "preset": preset_key,
            "hit_stop": preset.hit_stop,
            "shake_mag": 0.0 if self.reduced_motion else preset.shake_mag,
        })
        if len(self.impact_log) > 64:
            self.impact_log.pop(0)

    def _spawn_slam_fx(self, sparks, waves, dusts, x: float, y: float, heavy: bool = True) -> None:
        spawn_slam_fx(sparks, waves, dusts, x, y, heavy=heavy, fx_rng=self.rng_hub.fx)
        if y <= self.ring.max_y + 24.0:
            self.mat_ripples.append(MatRipple(x, y, heavy=heavy))

    def _lookup_wrestler_meta(self, wid: str) -> dict | None:
        if wid in ROSTER_BY_ID:
            return ROSTER_BY_ID[wid]
        if self.custom_legends is not None:
            return self.custom_legends.lookup(wid)
        return None

    def _ensure_wrestler_anims(self, wid: str) -> dict:
        if wid not in self.solo_anims:
            c_meta = self.custom_legends.lookup(wid) if (wid not in ROSTER_BY_ID and self.custom_legends is not None) else None
            if c_meta is not None:
                base_anims = self._ensure_wrestler_anims(c_meta["base_id"])
                self.solo_anims[wid] = build_custom_anims(base_anims, c_meta["palette_key"])
            elif self.load_assets:
                try:
                    self.solo_anims[wid] = load_single_wrestler_32bit(self.assets_dir, wid)
                except FileNotFoundError:
                    surf = pygame.Surface((64, 92), pygame.SRCALPHA)
                    self.solo_anims[wid] = {"idle": {"R": [(surf, 32)], "L": [(surf, 32)]}}
            else:
                surf = pygame.Surface((64, 92), pygame.SRCALPHA)
                self.solo_anims[wid] = {"idle": {"R": [(surf, 32)], "L": [(surf, 32)]}}
        return self.solo_anims[wid]

    def spawn_rumble_entrant(self, eno: int, wid: str, ctrl: str, opening: bool = False) -> Wrestler:
        anims = self._ensure_wrestler_anims(wid)
        if opening:
            sx, fac = (475.0, "R") if eno == 1 else (805.0, "L")
            sy = 385.0
        elif self.sim_style == SIM3D:
            from_left = (eno % 2 == 1)
            sx, fac = (SQ_CENTER_X - 290.0, "R") if from_left else (SQ_CENTER_X + 290.0, "L")
            sy = self.rng_hub.sim.uniform(SQ_CENTER_Y - 240.0, SQ_CENTER_Y + 240.0)
        else:
            from_left = (eno % 2 == 1)
            sx, fac = (260.0, "R") if from_left else (1020.0, "L")
            sy = self.rng_hub.sim.uniform(300.0, 440.0)
        nw = Wrestler(f"R{eno}", wid, sx, sy, fac, anims, team_id=eno, control=ctrl, role="active", rng=self.rng_hub.sim, meta_override=self._lookup_wrestler_meta(wid))
        nw.rumble_entry_no = eno
        nw.damage_taken_mult = 2.05
        apply_sim_style(nw, self.sim_style)
        if self.sim_style == SIM3D:
            nw.sim_dmg_scale = _SS.SIM3D_RUMBLE_DAMAGE_MULT     # rumbles keep moving: lighter damage pacing
        if not opening:
            nw.wakeup_guard = 0.85
            nw.rope_dir = 1.0 if fac == "R" else -1.0
            nw.start_state("rope_run")
        return nw

    def start_match(
        self,
        cfg: dict,
        sfx: SoundBank,
        keep_streak: bool = False,
        seed: int | None = None,
        on_loading=None,
        play_start_bell: bool = True,
    ) -> None:
        if seed is not None:
            self.rng_hub.reseed(seed)
            self.rng_hub.fx = random.Random(int(seed) ^ 0x5A5A5A5A)
        elif self.fixed_seed is not None:
            self.rng_hub.reseed(self.fixed_seed)
            self.rng_hub.fx = random.Random(int(self.fixed_seed) ^ 0x5A5A5A5A)
        else:
            fresh_seed = random.SystemRandom().randrange(1, 2**31)
            self.rng_hub.reseed(fresh_seed)

        self.match.rng = self.rng_hub.sim
        self.rumble.rng = self.rng_hub.sim
        self.clock.reset()
        self.edge_queue.clear()
        self.pair_contacts.reset()
        self.telemetry.reset()
        if sfx is not None and hasattr(sfx, "reset_match_audio_state"):
            sfx.reset_match_audio_state()

        base_ids = playable_ids(list(cfg["roster_ids"]))     # stored legends never enter a match
        self.p2_is_human = bool(cfg.get("p2_is_human", False))
        self.tag_control_mode = str(cfg.get("tag_control_mode", "2P_LOCAL" if self.p2_is_human else "1P_CPU"))
        self.match_mode = str(cfg.get("match_mode", "SINGLES"))
        self.ring_theme = str(cfg.get("ring_theme", "CLASSIC WWF"))
        self.grapple_mode = str(cfg.get("grapple_mode", "MASH"))
        self.rumble_entry = str(cfg.get("rumble_entry", "#1 IRONMAN"))
        self.rumble_interval = str(cfg.get("rumble_interval", "20s FAST"))
        self.rumble_humans = [str(i) for i in (cfg.get("rumble_humans") or ())]   # WRC22: 1-4 players
        self.held_extra = {}
        if "ai_difficulty" in cfg:
            self.ai_difficulty = normalize_difficulty(cfg.get("ai_difficulty"))
        self.match.ai_difficulty = self.ai_difficulty
        self.last_roster_ids = list(base_ids)
        self.career_meta = dict(cfg["career_meta"]) if isinstance(cfg.get("career_meta"), dict) else None
        self.tournament_meta = dict(cfg["tournament_meta"]) if isinstance(cfg.get("tournament_meta"), dict) else None
        self.ppv_meta = dict(cfg["ppv_meta"]) if isinstance(cfg.get("ppv_meta"), dict) else None
        self.booking_meta = dict(cfg["booking_meta"]) if isinstance(cfg.get("booking_meta"), dict) else None
        self.rules = MatchRules.from_dict(cfg.get("match_rules"))
        self.match.rules = self.rules
        self.last_match_rating = None
        self.training_dummy_mode = "STATIONARY"

        self.ladder.reset()
        self.belt.reset()
        self.rumble.reset()

        self.cpu_only = bool(cfg.get("cpu_only", False))
        if self.match_mode == "ROYAL RUMBLE":
            r_pool = cfg.get("rumble_pool")
            r_max = cfg.get("rumble_max_active")
            openers = self.rumble.setup(
                base_ids[0], self.rumble_entry, self.rumble_interval,
                size=coerce_rumble_size(cfg.get("rumble_size", DEFAULT_RUMBLE_SIZE),
                                        pool_len=len(r_pool) if r_pool else None),
                max_active=r_max,
                roster_pool=r_pool,
                spectate_all=self.cpu_only,
                human_ids=self.rumble_humans,
            )
            roster_ids = [wid for _, wid, _ in openers]
            target_n = 2
        else:
            openers = []
            if self.match_mode == "TAG TEAM":
                target_n = 4
            elif self.match_mode == "TRIPLE THREAT":
                target_n = 3
            elif self.match_mode == "FATAL 4-WAY":
                target_n = 4
            elif self.match_mode in ("6-MAN BRAWL", "ELIMINATION CHAMBER", "WARGAMES"):
                target_n = 6
            elif self.match_mode == "SURVIVOR SERIES":
                target_n = 8
            else:
                target_n = 2
            roster_ids = list(base_ids[:target_n])
            if len(roster_ids) < target_n:
                pool = [r["id"] for r in ROSTER if r["id"] not in roster_ids]
                self.rng_hub.sim.shuffle(pool)
                roster_ids.extend(pool[: target_n - len(roster_ids)])

        need_load = self.load_assets and (any(wid not in self.solo_anims for wid in roster_ids) or (self.ref_anims is None))
        if need_load and on_loading is not None:
            on_loading(self.match_mode, target_n)

        for wid in roster_ids:
            self._ensure_wrestler_anims(wid)
        if self.load_assets and self.ref_anims is None:
            try:
                self.ref_anims = load_referee_32bit(self.assets_dir)
                self.ref.anims = self.ref_anims
            except FileNotFoundError:
                self.ref_anims = None
        self.ref.bump_timer = 0.0
        self.ref.bump_vx = 0.0

        if not keep_streak:
            self.gauntlet_streak = 0
        self.match.grapple_mode = self.grapple_mode
        self.match.match_mode = self.match_mode
        self.match.reset()
        self.commentary.reset()
        self.atmosphere.reset(self.ring_theme)
        # Sim style: CLASSIC (trapezoid arcade ring) or SIM3D (square isotropic ring, free facing).
        self.sim_style = str(cfg.get("sim_style", CLASSIC))      # explicit per match; never sticky
        want_square = self.sim_style == SIM3D
        if want_square != isinstance(self.ring, SquareRing):
            self.ring = SquareRing(theme=self.ring_theme) if want_square else WrestlingRing(
                assets_dir=self.assets_dir if self.load_assets else None)
        self.match._frame_ring = self.ring
        set_tag_geometry(want_square)
        self.match.sim_log = []
        self.match.sim_rating = None
        self.match.elapsed_s = 0.0
        self._sim_sample_i = -1
        if self.sim_style == SIM3D:
            self.match.grapple_mode = "SIM"         # hidden-timing lock-up (sim_grapple.py)
        self.hell_in_a_cell = (self.match_mode == "HELL IN A CELL")
        if self.match_mode == "STEEL CAGE" and cfg.get("win_cage_escape") is not False:
            self.rules.win_cage_escape = True
        elif self.hell_in_a_cell:
            self.rules.win_cage_escape = False
        self.ring.reset(steel_cage=(self.match_mode == "STEEL CAGE"), tag_team=(self.match_mode == "TAG TEAM"), theme=self.ring_theme)
        self.sparks.clear()
        self.waves.clear()
        self.trails.clear()
        self.smears.clear()
        self.sweats.clear()
        self.dusts.clear()
        self.mat_ripples.clear()
        self.callouts.clear()
        self.crowd_fx.trigger_pop(0.85 if (target_n > 2 or self.match_mode in ("LADDER", "ROYAL RUMBLE")) else 0.6)
        self.trail_tick = 0.0
        self.hit_stop = 0.0
        self._chord_recent.clear()
        self.shake_timer = 0.0
        self.shake_mag = 0.0
        self.match_elapsed = 0.0
        self.impact_log.clear()
        self.crowd_fx.reduced_motion = self.reduced_motion
        self.ref.reset_match()

        self.wrestlers = []
        if self.match_mode == "ROYAL RUMBLE":
            for eno, wid, ctrl in openers:
                nw = self.spawn_rumble_entrant(eno, wid, ctrl, opening=True)
                if len(openers) > 2:                  # 3-4 players start together: spread them out
                    nw.x, nw.y, fac = _spawn_formation(len(openers))[eno - 1]
                    nw.face_toward(SQ_CENTER_X if self.sim_style == SIM3D else 640.0, nw.y)
                    nw.snapshot_prev()
                self.wrestlers.append(nw)
            self.match.flash_banner("ROYAL RUMBLE!  OVER THE TOP ROPE ELIMINATION!", 1.8)
        elif self.match_mode == "TAG TEAM":
            ax0, ay0, fac0 = TAG_APRON_POS[0]
            ax1, ay1, fac1 = TAG_APRON_POS[1]
            c_t1b = "P2" if self.tag_control_mode == "2P_COOP" else "CPU"
            c_t2a = "P2" if self.tag_control_mode == "2P_VS" else "CPU"
            tag_setup = [
                ("T1A", roster_ids[0], 475.0, 385.0, "R", 0, "P1", "active"),
                ("T1B", roster_ids[1], ax0, ay0, fac0, 0, c_t1b, "apron"),
                ("T2A", roster_ids[2], 805.0, 385.0, "L", 1, c_t2a, "active"),
                ("T2B", roster_ids[3], ax1, ay1, fac1, 1, "CPU", "apron"),
            ]
            for slot_n, wid, sx, sy, fac, tid, ctrl, role_s in tag_setup:
                self.wrestlers.append(Wrestler(slot_n, wid, sx, sy, fac, self.solo_anims[wid], team_id=tid, control=ctrl, role=role_s, rng=self.rng_hub.sim, meta_override=self._lookup_wrestler_meta(wid)))
        elif self.match_mode == "TRAINING":
            spawns = [(475.0, 385.0, "R"), (595.0, 385.0, "L")]
            for idx, (wid, (sx, sy, fac)) in enumerate(zip(roster_ids, spawns)):
                ctrl = "P1" if idx == 0 else ("P2" if self.p2_is_human else "CPU")
                self.wrestlers.append(Wrestler(f"P{idx + 1}", wid, sx, sy, fac, self.solo_anims[wid], team_id=idx, control=ctrl, rng=self.rng_hub.sim, meta_override=self._lookup_wrestler_meta(wid)))
            self.match.flash_banner("TRAINING MODE — F2: DUMMY   F3: RESET   F4: FINISHER", 2.0)
        else:
            spawns = _spawn_formation(len(roster_ids))
            while len(spawns) < len(roster_ids):
                k = len(spawns)
                spawns.append((440.0 + (k % 4) * 130.0, 310.0 + (k // 4) * 100.0, "R" if k % 2 == 0 else "L"))
            for idx, (wid, (sx, sy, fac)) in enumerate(zip(roster_ids, spawns)):
                ctrl = "P1" if idx == 0 else ("P2" if (idx == 1 and self.p2_is_human) else "CPU")
                self.wrestlers.append(Wrestler(f"P{idx + 1}", wid, sx, sy, fac, self.solo_anims[wid], team_id=idx, control=ctrl, rng=self.rng_hub.sim, meta_override=self._lookup_wrestler_meta(wid)))
            if self.match_mode == "LADDER":
                self.match.flash_banner("LADDER MATCH!  UNHOOK THE GOLD BELT TO WIN!", 1.8)
        if len(self.wrestlers) >= 2 and self.match_mode != "TRAINING":
            self.commentary.trigger("match_start", a=self.wrestlers[0].name, b=self.wrestlers[1].name, arena=self.ring_theme, priority=40, cooldown=4.0)
        start_dmg = cfg.get("starting_damage") if isinstance(cfg.get("starting_damage"), dict) else {}
        for w in self.wrestlers:
            if getattr(self, "cpu_only", False):
                w.control = "CPU"
            apply_sim_style(w, self.sim_style)
        for w in self.wrestlers:
            if self.rules.starting_momentum > 0.0:
                w.momentum = max(0.0, min(100.0, float(self.rules.starting_momentum)))
            if w.roster_id in start_dmg:
                w.damage = max(0.0, min(80.0, float(start_dmg[w.roster_id])))
            resolve_target(w, self.wrestlers, self.match)
        if self.career_meta is not None:
            # Sprint 3 Career Manager, Overness & Weekly Backstage Promo Perks!
            if self.wrestlers:
                p_lead = self.wrestlers[0]
                mgr_id = str(self.career_meta.get("manager_id", "NONE"))
                p_promo = str(self.career_meta.get("pending_promo", ""))
                ovr_v = int(self.career_meta.get("overness", 20))
                if ovr_v >= 80:
                    p_lead.add_momentum(10.0)
                elif ovr_v >= 50:
                    p_lead.add_momentum(5.0)
                if p_promo == "FACE_PROMO":
                    p_lead.add_momentum(15.0)
                if mgr_id == "ELIZABETH":
                    p_lead.add_momentum(12.0)
                    p_lead.fighting_spirit += 1
                elif mgr_id == "HEENAN":
                    p_lead.add_momentum(15.0)
            if self.career_meta.get("nemesis_ambush") and self.wrestlers:
                self.wrestlers[0].damage = min(100.0, self.wrestlers[0].damage + self.wrestlers[0].sim_dmg_scale * (12.0))
                self.wrestlers[0].add_momentum(35.0)
                self.match.flash_banner("NEMESIS AMBUSH!!  +35% PAYBACK MOMENTUM!", 2.2)
            else:
                self.match.flash_banner(str(self.career_meta.get("banner", "WWF CHAMPIONSHIP CAREER!")), 2.1)
        elif self.tournament_meta is not None:
            self.match.flash_banner(str(self.tournament_meta.get("banner", "KING OF THE RING!")), 2.0)
        elif self.ppv_meta is not None:
            self.match.flash_banner(f"{self.ppv_meta.get('brand', 'PPV')} • {self.ppv_meta.get('slot_label', '')}", 2.0)
        elif self.booking_meta is not None:
            b_title = f" • {self.booking_meta.get('belt_kind')} TITLE" if self.booking_meta.get("is_title") else ""
            self.match.flash_banner(f"{self.booking_meta.get('show_name', 'SHOW')} • {self.booking_meta.get('slot_label', '')}{b_title}", 2.0)

        attach_action_director(self)
        if play_start_bell:
            sfx.set_mode("match")
            sfx.play_bell_start()

    def rematch_cfg(self, keep_streak: bool = False) -> dict:
        ids = list(self.last_roster_ids)
        if keep_streak and self.match_mode == "GAUNTLET":
            next_opp = self.rng_hub.sim.choice([r["id"] for r in ROSTER if r["id"] != ids[0]])
            ids = [ids[0], next_opp]
        out_cfg = {
            "roster_ids": ids,
            "p2_is_human": False if keep_streak else self.p2_is_human,
            "tag_control_mode": self.tag_control_mode,
            "match_mode": self.match_mode,
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "rumble_entry": self.rumble_entry,
            "rumble_interval": self.rumble_interval,
            "rumble_humans": list(self.rumble_humans),
            "rumble_size": getattr(self.rumble, "size", 20),
            "ai_difficulty": self.ai_difficulty,
            "sim_style": self.sim_style,
        }
        if not self.rules.is_default():
            out_cfg["match_rules"] = self.rules.to_dict()
        if self.career_meta is not None:
            out_cfg["career_meta"] = dict(self.career_meta)
        if self.tournament_meta is not None:
            out_cfg["tournament_meta"] = dict(self.tournament_meta)
        if self.ppv_meta is not None:
            out_cfg["ppv_meta"] = dict(self.ppv_meta)
        if self.booking_meta is not None:
            out_cfg["booking_meta"] = dict(self.booking_meta)
        return out_cfg

    def cycle_ai_difficulty(self, sfx: SoundBank | None = None) -> str:
        idx = (AI_DIFFICULTIES.index(self.ai_difficulty) + 1) % len(AI_DIFFICULTIES)
        self.ai_difficulty = AI_DIFFICULTIES[idx]
        self.match.ai_difficulty = self.ai_difficulty
        self.match.flash_banner(f"CPU DIFFICULTY: {self.ai_difficulty} (F5)", 1.0)
        if sfx is not None:
            sfx.play("ui_move")
        return self.ai_difficulty

    TRAINING_DAMAGE_PRESETS: tuple[tuple[float, str], ...] = (
        (0.0, "LOW 0%"),
        (45.0, "MED 45%"),
        (75.0, "HIGH 75%"),
        (90.0, "CRIT 90%"),
    )

    def cycle_training_dummy(self, sfx: SoundBank | None = None) -> str:
        idx = (self.TRAINING_MODES.index(self.training_dummy_mode) + 1) % len(self.TRAINING_MODES)
        self.training_dummy_mode = self.TRAINING_MODES[idx]
        self.match.flash_banner(f"DUMMY MODE: {self.training_dummy_mode}", 1.1)
        if sfx is not None:
            sfx.play("ui_move")
        return self.training_dummy_mode

    def set_training_damage_tier(self, preset_idx: int, sfx: SoundBank | None = None) -> tuple[float, str]:
        """Set dummy damage directly to a 4-tier grapple preset (0%=LOW, 45%=MED, 75%=HIGH, 90%=CRIT)."""
        idx = int(preset_idx) % len(self.TRAINING_DAMAGE_PRESETS)
        self.training_damage_preset_idx = idx
        dmg, label = self.TRAINING_DAMAGE_PRESETS[idx]
        if len(self.wrestlers) >= 2:
            self.wrestlers[1].damage = dmg
            self.wrestlers[1].since_hit_timer = 0.0
        self.match.flash_banner(f"DUMMY DAMAGE TIER: {label}", 1.1)
        if sfx is not None:
            sfx.play("ui_move")
        return dmg, label

    def cycle_training_damage_preset(self, sfx: SoundBank | None = None) -> tuple[float, str]:
        return self.set_training_damage_tier(self.training_damage_preset_idx + 1, sfx=sfx)

    def trigger_training_pin_drill(self, sfx: SoundBank | None = None) -> bool:
        """Practice Timed Kick-Outs on demand in Training Ring without altering non-Training modes."""
        if self.match_mode != "TRAINING" or len(self.wrestlers) < 2:
            return False
        p1, p2 = self.wrestlers[0], self.wrestlers[1]
        self.match.reset()
        self.edge_queue.clear()
        p1.outside_ring = False
        p2.outside_ring = False
        p1.ring_zone = "ring"
        p2.ring_zone = "ring"
        p1.x, p1.y, p1.z = 640.0, 385.0, 0.0
        p2.x, p2.y, p2.z = 626.0, 385.0, 0.0
        p1.vx = p1.vy = p1.vz = 0.0
        p2.vx = p2.vy = p2.vz = 0.0
        p1.damage = max(p1.damage, 65.0)
        p1.down_duration = 5.0
        p1.start_state("down")
        p2.start_state("idle")
        p1.snapshot_prev()
        p2.snapshot_prev()
        use_sfx = sfx if sfx is not None else SoundBank()
        ok = self.match.try_pin(p2, p1, use_sfx)
        if ok:
            self.match.flash_banner("PIN DRILL! HIT A/B/X/Y IN GREEN ZONE!", 1.5)
        return ok

    def reset_training_positions(self, sfx: SoundBank | None = None) -> None:
        if len(self.wrestlers) < 2:
            return
        self.match.reset()
        self.edge_queue.clear()
        self.pair_contacts.reset()
        self.telemetry.reset()
        self.hit_stop = 0.0
        self._chord_recent.clear()
        self.shake_timer = 0.0
        for w, (sx, sy, fac) in zip(self.wrestlers[:2], ((475.0, 385.0, "R"), (575.0, 385.0, "L"))):
            w.x, w.y, w.z = sx, sy, 0.0
            w.snapshot_prev()
            w.vx = w.vy = w.vz = 0.0
            w.facing = fac
            w.outside_ring = False
            w.ring_zone = "ring"
            w.damage = 0.0
            w.stamina = 100.0
            w.momentum = 0.0
            w.dizzy_meter = 0.0
            w.dizzy_timer = 0.0
            w.hits_taken_chain = 0
            w.finisher_stun_timer = 0.0
            w.wakeup_guard = 0.0
            w.manual_target_lock = False
            w.post_interaction_grace_ticks = 0
            w.clear_buffer()
            w.start_state("idle")
        self.ref.reset_match()
        self.match.flash_banner("TRAINING RESET!", 0.8)
        if sfx is not None:
            sfx.play("ui_confirm")

    def resolve_players(self, pad2=None) -> tuple[list[Wrestler], Wrestler | None, Wrestler | None, bool]:
        p2_human_active = (self.p2_is_human or (pad2 is not None)) and (self.match_mode != "ROYAL RUMBLE")
        active_now = [w for w in self.wrestlers if w.role == "active"]
        non_elim = [w for w in self.wrestlers if w.role != "eliminated"]
        # Search non-eliminated wrestlers FIRST so Tag Team apron players (2P_COOP / 2P_VS) keep P1/P2 ownership!
        p1 = next((w for w in non_elim if w.control == "P1"), active_now[0] if active_now else (self.wrestlers[0] if self.wrestlers else None))
        p2 = next((w for w in non_elim if w.control == "P2"), self.wrestlers[1] if len(self.wrestlers) >= 2 else None)
        if self.match_mode not in ("TAG TEAM", "ROYAL RUMBLE") and len(self.wrestlers) >= 2:
            self.wrestlers[1].control = "P2" if p2_human_active else "CPU"
            p2 = self.wrestlers[1]
        return active_now, p1, p2, p2_human_active

    def edge_actor(self, player: str, p1, p2):
        """The wrestler a player's button press goes to. In a Rumble that is only ever the one he controls:
        the p1 / p2 fallbacks would hand an eliminated player's presses to somebody else (WRC22)."""
        if self.match_mode == "ROYAL RUMBLE":
            return next((w for w in self.wrestlers if w.role == "active" and w.control == player), None)
        return p1 if player == "P1" else (p2 if player == "P2" else None)

    def push_edge(self, player: str, btn: str, sx: float = 0.0, sy: float = 0.0, tick: int | None = None) -> None:
        if self.clock.is_paused or not btn:
            return
        if getattr(self, "stick_transform", None) is not None:
            sx, sy = self.stick_transform(sx, sy)      # 3D match in the main app: camera-relative stick
        stamp = self.clock.tick if tick is None else int(tick)
        self.edge_queue.push(player, btn, sx, sy, stamp)

    def handle_action(self, actor: Wrestler, btn: str, stick_x: float, stick_y: float, sfx: SoundBank, from_buffer: bool = False, defer_contest: bool = False) -> None:
        if self.match.is_victory or self.rumble.p1_eliminated_menu:
            return
        if self.rumble.active:
            el_cur = self.rumble.elim_for(actor)
            if el_cur is not None:
                el_cur.on_button(actor, btn, sfx)
                return
        if actor.role == "apron":
            partner = get_partner(actor, self.wrestlers)
            if btn == "TAUNT" and partner is not None:
                partner.add_momentum(6.0)
                sfx.play_crowd_pop(0.40)
                self.callouts.append(FloatingCallout("CHEER! +MOMENTUM", actor.x, actor.y - 110.0, (112, 244, 152)))
            elif btn in ("A", "B", "RING") and actor.save_cooldown <= 0.0:
                pin_it = self.match.active_pin_or_sub()
                if pin_it is not None and pin_it.victim is partner:
                    actor.role = "active"
                    actor.is_legal = False
                    actor.save_runin_timer = 5.0
                    actor.returning_to_apron = False
                    if actor.free_facing:
                        ring_cross.step_in(actor, RUN_IN_RATE)
                    else:
                        actor.x, actor.y = TAG_CORNER_IN[actor.team_id]
                    actor.snapshot_prev()
                    sfx.play("partner_save", x=actor.x)
                    self.callouts.append(FloatingCallout("PARTNER SAVE!!", actor.x, actor.y - 122.0, (112, 232, 255)))
            return
        if self.match.is_busy(actor):
            self.match.on_button(actor, btn, stick_x, stick_y, sfx, self.callouts, defer_contest=defer_contest)
            return

        if actor.state == "down_roll" and btn in ("A", "B", "X", "Y"):
            return                                       # WRC48: nothing is thrown out of the middle of a roll
        # Active Genesis-style ground wake-up recovery when downed and unpinned!
        if actor.state == "down" and btn in ("A", "B", "X", "Y"):
            if actor.mash_wakeup():
                sfx.play("mash", x=actor.x, variant=0)
            return

        if btn == "TARGET":
            nxt = cycle_target(actor, self.wrestlers)
            if nxt is not None:
                if (
                    actor.state in ("idle", "walk", "run", "block")
                    and actor.ring_zone not in ("apron_l", "apron_r")
                    and abs(nxt.x - actor.x) > FACING_LOCK_HYSTERESIS_X
                ):
                    actor.facing = "R" if nxt.x > actor.x else "L"
                self.callouts.append(FloatingCallout(f"LOCK: {nxt.name}", nxt.x, nxt.y - 118.0, (255, 118, 112)))
                sfx.play("ui_move")
            return

        ad = getattr(self, "action_director", None)
        if ad is not None and ad.on_defensive_press(self, actor, btn, sfx):
            return

        # Anti-bleed grace window right after exiting a throw/grapple/pin/sub absorbs trailing mash taps!
        if (
            not from_buffer
            and actor.post_interaction_grace_ticks > 0
            and btn in ("A", "B", "X", "Y")
            and actor.state not in ("top_rope", "cage_top", "ladder_top")
        ):
            return

        if self.match_mode == "LADDER":
            if actor.state == "ladder_top":
                other_cl = self.ladder.other_climber(actor)
                if btn == "B":
                    tgt_dive = resolve_target(actor, self.wrestlers, self.match, stick_x=stick_x, stick_y=stick_y)
                    self.ladder.release_climber(actor)
                    actor.trigger_dive(sfx, from_ladder=True, target=tgt_dive)
                    self.crowd_fx.trigger_pop(1.0)
                    self.match.flash_banner(f"{actor.name} LEAPS OFF THE LADDER!!", 1.15)
                    self.callouts.append(FloatingCallout("LADDER DIVE!!", actor.x, actor.y - 165.0, (255, 224, 72)))
                elif btn == "A" and other_cl is not None:
                    other_cl.ladder_hits_taken += 1
                    other_cl.hit_flash = 0.14
                    other_cl.damage = min(100.0, other_cl.damage + other_cl.sim_dmg_scale * (4.5 * actor.power_mult))
                    self.sparks.append(HitSpark((actor.x + other_cl.x) * 0.5, actor.y - actor.z - 50.0, heavy=True))
                    sfx.play("punch_2", x=other_cl.x)
                    if other_cl.ladder_hits_taken >= 2 or other_cl.damage >= 65.0:
                        self.ladder.release_climber(other_cl)
                        other_cl.start_state("fall")
                        other_cl.vx = -280.0 if other_cl.ladder_side == "left" else 280.0
                        other_cl.vz = 240.0
                        self.belt.on_climber_fall()
                        sfx.play("kick", x=other_cl.x)
                        sfx.play("crowd_ooh")
                        self.crowd_fx.trigger_pop(0.95)
                        self.callouts.append(FloatingCallout("KNOCKED OFF LADDER!!", other_cl.x, other_cl.y - 140.0, (255, 112, 72)))
                    else:
                        self.callouts.append(FloatingCallout("LADDER SHOT!", other_cl.x, other_cl.y - 135.0, (255, 228, 92)))
                elif btn in ("A", "X") and self.ladder.under_belt():
                    self.belt.unhook_prog = min(1.0, self.belt.unhook_prog + 0.11)
                    self.belt.pulse_sway(self.rng_hub.fx.choice((-2.2, 2.2)))
                    sfx.play("belt_chain", x=BELT_WORLD_X)
                return
            if actor.state == "ladder_climb":
                if btn in ("Y", "A"):
                    actor.z = min(92.0, actor.z + 13.0)
                    sfx.play("ladder_climb", x=actor.x)
                elif btn == "B":
                    self.ladder.release_climber(actor)
                    actor.z = 0.0
                    actor.start_state("idle")
                return
            if self.ladder.state == "carried" and self.ladder.carrier is actor:
                if btn in ("Y", "RING"):
                    if self.ladder.setup_upright(actor, self.ring, sfx):
                        msg = "LADDER SET UNDER THE BELT!" if self.ladder.under_belt() else "LADDER SET UP!"
                        self.callouts.append(FloatingCallout(msg, self.ladder.x, self.ladder.y - 122.0, (255, 224, 72)))
                    return
                if btn == "B":
                    self.ladder.drop(actor)
                    sfx.play("ladder_crash", x=actor.x, volume=0.72)
                    return
                if btn == "A":
                    actor.has_ladder = True
                    actor.trigger_punch(sfx)
                    return

        if actor.state == "cage_top":
            if cage_escape.is_out(actor):
                return                         # over the rail: he is on his way down
            if btn in ("A", "B"):
                tgt_dive = resolve_target(actor, self.wrestlers, self.match, stick_x=stick_x, stick_y=stick_y)
                actor.trigger_dive(sfx, from_cage=True, target=tgt_dive)
                self.telemetry.top_rope_dives += 1
                self.telemetry.record_move("CAGE DIVE")
                self.telemetry.record_moment(f"{actor.name} LEAPS OFF THE 18-FT BLUE STEEL CAGE!!", 92)
                self.commentary.trigger("cage_dive", a=actor.name, priority=88, crowd_fx=self.crowd_fx, a_align=actor.alignment)
                self.crowd_fx.trigger_pop(1.0)
                self.match.flash_banner(f"{actor.name} LEAPS OFF THE STEEL CAGE!!", 1.15)
                self.callouts.append(FloatingCallout("OFF THE CAGE!!", actor.x, actor.y - 165.0, (255, 224, 72)))
            elif self.rules.win_cage_escape and btn in ("Y", "RING"):
                actor.cage_escape_prog = min(1.0, actor.cage_escape_prog + 0.16)
                self.ring.trigger_cage_shake(14.0)
                sfx.play("cage_climb", x=actor.x)
                if actor.cage_escape_prog >= 1.0:
                    cage_escape.over_the_top(self, actor, sfx)
            elif btn == "X":
                top_z = 116.0 if actor.cage_wall == "back" else 138.0
                actor.state = "cage_climb"
                actor.z = top_z - 18.0
            return

        if actor.state == "cage_climb":
            if btn in ("Y", "A"):
                top_z = 116.0 if actor.cage_wall == "back" else 138.0
                actor.z = min(top_z - 2.0, actor.z + 14.0)
                sfx.play("cage_climb", x=actor.x)
            elif btn == "B":
                actor.z = 0.0
                actor.start_state("idle")
            return

        if not actor.can_act() and actor.state != "top_rope":
            if not from_buffer:
                actor.queue_input(btn, stick_x, stick_y)
            return

        if btn == "TAUNT":
            if actor.trigger_taunt(sfx):
                t_align = getattr(actor, "alignment", "face")
                if t_align == "heel":
                    sfx.play("crowd_boo")
                    self.crowd_fx.trigger_pop(0.45)
                    self.atmosphere.add_heat(10.0)
                    t_col = (255, 118, 92)
                elif t_align == "tweener":
                    sfx.play_crowd_pop(0.70)
                    self.crowd_fx.trigger_pop(0.65)
                    self.atmosphere.add_heat(10.0)
                    t_col = (255, 214, 72)
                else:
                    sfx.play_crowd_pop(0.65)
                    self.crowd_fx.trigger_pop(0.60)
                    self.atmosphere.add_heat(7.0)
                    t_col = (118, 244, 198)
                self.commentary.trigger(
                    "signature_taunt", a=actor.name, arena=self.ring_theme, priority=56, cooldown=8.0,
                    crowd_fx=self.crowd_fx, a_align=t_align, a_id=actor.roster_id,
                )
                self.callouts.append(FloatingCallout(actor.taunt_callout, actor.x, actor.y - 124.0, t_col))
            return

        if btn == "RING":
            if self.ring.steel_cage:
                self.ring.trigger_cage_shake(14.0)
                sfx.play("cage_clang", x=actor.x, volume=0.75)
                if not self.rules.win_cage_escape:
                    self.callouts.append(FloatingCallout("NO ESCAPE! PIN OR SUBMIT!", actor.x, actor.y - 118.0, (116, 194, 255)))
                return
            if self.match_mode == "ROYAL RUMBLE":
                self.callouts.append(FloatingCallout("STAY INSIDE THE ROPES!", actor.x, actor.y - 118.0, (255, 182, 82)))
                return
            if self.match_mode == "LADDER" and not actor.outside_ring:
                if self.ladder.state == "floor_flat" and self.ladder.pick_up(actor, sfx):
                    self.callouts.append(FloatingCallout("LADDER GRABBED!", actor.x, actor.y - 120.0, (226, 236, 248)))
                    return
                if self.ladder.state == "standing" and self.ladder.near_base(actor.x, actor.y, radius=110.0):
                    launched = self.ladder.tip_over(1.0 if actor.x <= self.ladder.x else -1.0, self.ring, sfx, self.belt)
                    if launched:
                        self.crowd_fx.trigger_pop(1.0)
                        self.match.flash_banner(f"{actor.name} TIPS THE LADDER OVER!!", 1.2)
                        self.callouts.append(FloatingCallout("LADDER CRASH!!", self.ladder.x, self.ladder.y - 140.0, (255, 112, 72)))
                    return
            if self.ring.tag_team:
                if actor.is_legal and near_own_tag_corner(actor):
                    partner = get_partner(actor, self.wrestlers)
                    if partner is not None and execute_tag(actor, partner, self.tag_control_mode, self.match, sfx, self.crowd_fx, self.callouts, sparks=self.sparks, waves=self.waves):
                        return
                # In Tag Team, E near your corner tags your partner; don't bail to ringside if far from corner
                if self.sim_style == SIM3D:
                    self.callouts.append(FloatingCallout("MOVE TO YOUR CORNER TO TAG!", actor.x, actor.y - 118.0, (255, 214, 72)))
                    return
            actor.ring_mates = self.wrestlers
            zone_msg = actor.toggle_ring_exit_enter(self.ring, sfx, stick_x=stick_x, stick_y=stick_y)
            if zone_msg:
                if getattr(actor, "_heel_bailout_pending", False) and zone_msg == "RINGSIDE":
                    actor._heel_bailout_pending = False
                    sfx.play("crowd_boo")
                    self.atmosphere.add_heat(8.0)
                    self.commentary.trigger("heel_bailout", a=actor.name, priority=66, cooldown=10.0, crowd_fx=self.crowd_fx, a_align="heel")
                    self.callouts.append(FloatingCallout("HEEL BAIL-OUT!!", actor.x, actor.y - 122.0, (255, 118, 92)))
                else:
                    actor._heel_bailout_pending = False
                    self.callouts.append(FloatingCallout(zone_msg, actor.x, actor.y - 118.0, (132, 218, 255)))
            elif self.sim_style == SIM3D and getattr(actor, "control", "CPU") in ("P1", "P2"):
                hint_txt = "MOVE NEAR RING TO ENTER" if actor.outside_ring else "MOVE NEAR ROPES TO EXIT"
                self.callouts.append(FloatingCallout(hint_txt, actor.x, actor.y - 118.0, (255, 214, 72)))
            return

        if self.match_mode == "LADDER" and not actor.outside_ring:
            if btn == "Y" and self.ladder.state == "standing" and self.ladder.start_climb(actor, sfx):
                self.callouts.append(FloatingCallout("CLIMBING LADDER!", actor.x, actor.y - 122.0, (255, 224, 72)))
                return
            if btn == "X" and self.ladder.state == "standing" and self.ladder.near_base(actor.x, actor.y, radius=108.0) and (self.ladder.has_climbers() or not any(abs(e.x - actor.x) <= 92.0 and abs(e.y - actor.y) <= 42.0 for e in active_enemies(actor, self.wrestlers))):
                launched = self.ladder.tip_over(1.0 if actor.x <= self.ladder.x else -1.0, self.ring, sfx, self.belt)
                self.crowd_fx.trigger_pop(1.0 if launched else 0.5)
                if launched:
                    self.match.flash_banner(f"{actor.name} TIPS THE LADDER OVER!!", 1.2)
                    self.callouts.append(FloatingCallout("LADDER CRASH!!", self.ladder.x, self.ladder.y - 140.0, (255, 112, 72)))
                else:
                    self.callouts.append(FloatingCallout("LADDER TIPPED!", self.ladder.x, self.ladder.y - 110.0, (214, 224, 240)))
                return
            if btn == "X" and self.ladder.state == "floor_flat" and self.ladder.pick_up(actor, sfx):
                self.callouts.append(FloatingCallout("LADDER GRABBED!", actor.x, actor.y - 120.0, (226, 236, 248)))
                return

        if self.ring.tag_team and btn in ("X", "A") and actor.is_legal:
            if try_corner_double_team(actor, self.wrestlers, self.match, self.ring, sfx, self.sparks, self.waves, self.dusts, self.crowd_fx, self.callouts):
                return

        if self.ring.steel_cage and btn in ("X", "A"):
            for e in active_enemies(actor, self.wrestlers):
                if e.state in ("cage_climb", "cage_top") and not cage_escape.is_out(e) and abs(e.x - actor.x) <= 98.0 and abs(e.y - actor.y) <= 68.0:
                    e.start_state("fall")
                    e.damage = min(100.0, e.damage + e.sim_dmg_scale * (7.5))
                    e.vz = 120.0
                    e.vx = 185.0 if e.x < 640.0 else -185.0
                    e.vy = 85.0 if e.y < 340.0 else -65.0
                    self.ring.trigger_cage_shake(38.0)
                    sfx.play("cage_clang", x=e.x)
                    sfx.play("crowd_ooh")
                    self.crowd_fx.trigger_pop(0.85)
                    self.sparks.append(HitSpark(e.x, e.y - e.z * 0.5, heavy=True))
                    self.match.flash_banner(f"{actor.name} YANKS {e.name} OFF THE CAGE!!", 1.1)
                    self.callouts.append(FloatingCallout("PULLED OFF CAGE!!", e.x, e.y - 135.0, (255, 118, 72)))
                    return

        if btn == "X" and actor.outside_ring and not actor.has_chair and not actor.weapon_kind:
            wkind = self.ring.try_pickup_ringside_weapon(actor.x, actor.y, radius=96.0)
            if wkind == "chair":
                actor.has_chair = True
                actor.weapon_kind = "chair"
                actor.weapon_uses = 1
                sfx.play("chair_pickup", x=actor.x)
                self.match.flash_banner(f"{actor.name} GRABS THE STEEL CHAIR!", 0.95)
                self.callouts.append(FloatingCallout("STEEL CHAIR!", actor.x, actor.y - 125.0, (214, 224, 240)))
                return
            if wkind == "kendo_stick":
                actor.weapon_kind = "kendo_stick"
                actor.weapon_uses = 3
                sfx.play("chair_pickup", x=actor.x)
                self.match.flash_banner(f"{actor.name} GRABS THE KENDO STICK! (3 HITS)", 1.05)
                self.callouts.append(FloatingCallout("KENDO STICK!", actor.x, actor.y - 125.0, (248, 214, 128)))
                return
            if wkind == "bell_hammer":
                actor.weapon_kind = "bell_hammer"
                actor.weapon_uses = 1
                sfx.play("chair_pickup", x=actor.x)
                self.match.flash_banner(f"{actor.name} GRABS THE RING BELL HAMMER!!", 1.05)
                self.callouts.append(FloatingCallout("BELL HAMMER!", actor.x, actor.y - 125.0, (255, 224, 68)))
                return

        enemies = active_enemies(actor, self.wrestlers)
        same_zone = [e for e in enemies if e.outside_ring == actor.outside_ring]
        tgt = resolve_target(actor, self.wrestlers, self.match, stick_x=stick_x, stick_y=stick_y)

        if btn == "FIN":
            cands = ([tgt] if tgt is not None else []) + [e for e in same_zone if e is not tgt]
            for c in cands:
                if self.match.try_finisher(actor, c, sfx):
                    return
            return

        downed_near = [e for e in same_zone if actor.near_downed(e) and not self.match.is_busy(e)]
        if downed_near:
            d_tgt = tgt if tgt in downed_near else min(downed_near, key=lambda e: math.hypot(e.x - actor.x, e.y - actor.y))
            if actor.free_facing and handle_ground_action(self, actor, d_tgt, btn, stick_x, stick_y, sfx):
                return
            if btn == "X" and stick_y > 0.45:
                # Sprint 2: Heel / Near-Rope Dirty Pin when opponent is in pin-danger zone (>=74% dmg or finisher-stunned)!
                near_ropes_d = self.ring.is_near_ropes(d_tgt.x, d_tgt.y)
                can_dirty_pin = (
                    not actor.outside_ring
                    and self.rules.win_pin
                    and self.match_mode not in ("LADDER", "ROYAL RUMBLE")
                    and (d_tgt.damage >= 74.0 or d_tgt.finisher_stun_timer > 0.0)
                    and (actor.alignment == "heel" or actor.trait == "dirty_heel" or near_ropes_d)
                )
                if can_dirty_pin and self.match.try_pin(actor, d_tgt, sfx, dirty=True, near_ropes=near_ropes_d):
                    self.callouts.append(
                        FloatingCallout("FEET ON ROPES!!" if near_ropes_d else "PULLING TIGHTS!!", d_tgt.x, d_tgt.y - 118.0, (255, 118, 86))
                    )
                    return
                dq_mode = self.rules.dq_enabled and self.match_mode in ("SINGLES", "TAG TEAM")
                if dq_mode and self.ref.is_watching(actor.x, actor.y):
                    w_cnt = self.ref.dq_warnings.get(id(actor), 0) + 1
                    self.ref.dq_warnings[id(actor)] = w_cnt
                    sfx.play("ref_whistle", x=self.ref.x)
                    sfx.play("crowd_boo")
                    if w_cnt >= 2:
                        sfx.play_bell_finish()
                        sfx.set_mode("victory")
                        self.match.finalize_victory(
                            d_tgt, actor, f"DISQUALIFICATION!!  {d_tgt.name} WINS!",
                            self.wrestlers, sfx, elapsed=self.match_elapsed, reason="dq",
                        )
                        self.callouts.append(FloatingCallout("DQ!! CAUGHT BY REF!", actor.x, actor.y - 135.0, (255, 86, 72)))
                    else:
                        actor.start_state("hit")
                        self.match.flash_banner(f"REF WARNING ({w_cnt}/2)! STOP CHOKING!!", 1.1)
                        self.callouts.append(FloatingCallout("REF WARNING!!", self.ref.x, self.ref.y - 110.0, (255, 198, 72)))
                else:
                    d_tgt.damage = min(100.0, d_tgt.damage + d_tgt.sim_dmg_scale * (7.5 * actor.power_mult))
                    d_tgt.since_hit_timer = 0.0
                    d_tgt.hit_flash = 0.14
                    d_tgt.down_duration = min(4.0, d_tgt.down_duration + 0.65)
                    actor.add_momentum(5.0)
                    actor.trigger_stomp(d_tgt, sfx)
                    sfx.play("grab", x=d_tgt.x)
                    sfx.play("crowd_boo")
                    self.crowd_fx.trigger_pop(0.55)
                    self.callouts.append(FloatingCallout("DIRTY CHOKEHOLD!!", d_tgt.x, d_tgt.y - 115.0, (255, 128, 86)))
                return
            if btn == "A":
                self.match.try_hair_pullup(actor, d_tgt, sfx)
                return
            elif btn == "Y":
                if stick_y < -0.35:
                    actor.trigger_fist_drop(d_tgt, sfx)
                elif (abs(stick_x) > 0.35 or stick_y > 0.35) and can_use_pack05_ground_attack(actor, "LEG DROP"):
                    actor.trigger_leg_drop(d_tgt, sfx)
                else:
                    actor.trigger_elbow_drop(d_tgt, sfx)
                self.telemetry.strikes_started += 1
                return
            elif btn == "B":
                if stick_y > 0.35:
                    actor.trigger_elbow_drop(d_tgt, sfx)
                elif abs(stick_x) > 0.35 or stick_y < -0.35:
                    actor.trigger_knee_drop(d_tgt, sfx)
                else:
                    actor.trigger_stomp(d_tgt, sfx)
                self.telemetry.strikes_started += 1
                return
            elif btn == "X":
                if stick_y < -0.35 and actor.momentum < 100.0:
                    if self.match.try_midmatch_submission(actor, d_tgt, self.ring, sfx, callouts=self.callouts):
                        return
                self.match.try_pin(actor, d_tgt, sfx)
                return

        if actor.ring_zone in ("apron_l", "apron_r") and btn in ("A", "B"):
            if not can_use_springboard(actor.weight_class):
                if btn == "A":
                    actor.trigger_punch(sfx)
                else:
                    actor.trigger_kick(sfx)
                self.telemetry.strikes_started += 1
                self.callouts.append(FloatingCallout("APRON CLUB!!", actor.x, actor.y - 122.0, (255, 198, 92)))
                return
            actor.trigger_dive(sfx, from_apron=True, target=tgt)
            self.telemetry.strikes_started += 1
            self.telemetry.top_rope_dives += 1
            self.telemetry.record_move("SPRINGBOARD DIVE")
            self.commentary.trigger("top_dive", a=actor.name, priority=68, crowd_fx=self.crowd_fx, a_align=actor.alignment)
            self.crowd_fx.trigger_pop(0.85)
            self.callouts.append(FloatingCallout("SPRINGBOARD DIVE!!", actor.x, actor.y - 132.0, (255, 224, 72)))
            return

        if actor.state == "top_rope" and btn in ("A", "B"):
            dive_name = resolve_top_rope_dive_variant(actor, tgt, btn)
            dv_key = "crossbody" if dive_name == "FLYING CROSSBODY" else ("frog_splash" if dive_name == "FROG SPLASH" else "")
            actor.trigger_dive(sfx, target=tgt, dive_variant=dv_key)
            self.telemetry.strikes_started += 1
            self.telemetry.top_rope_dives += 1
            self.telemetry.record_move(dive_name)
            self.commentary.trigger("top_dive", a=actor.name, priority=68, crowd_fx=self.crowd_fx, a_align=actor.alignment)
            self.crowd_fx.trigger_pop(0.90 if dv_key == "frog_splash" else 0.75)
            lbl_dive = f"{dive_name}!!" if dive_name != "DIVING ELBOW" else "TOP ROPE DIVE!!"
            self.callouts.append(FloatingCallout(lbl_dive, actor.x, actor.y - 140.0, (255, 224, 72)))
            return

        if btn in ("A", "B") and actor.state in ("rope_run", "rope_rebound"):
            for c in same_zone:
                if c.state == "corner_stun" and self.match.try_corner_interaction(actor, c, sfx, kind="splash" if btn == "A" else "splash_b", callouts=self.callouts):
                    return

        if btn == "A":
            actor.trigger_punch(sfx)
            self.telemetry.strikes_started += 1
        elif btn == "B":
            actor.trigger_kick(sfx)
            self.telemetry.strikes_started += 1
        elif btn == "Y":
            actor.trigger_rope_or_corner(stick_x, self.ring, sfx, stick_y=stick_y)
        elif btn == "X":
            ordered = ([tgt] if tgt is not None else []) + sorted(
                [e for e in same_zone if e is not tgt],
                key=lambda e: math.hypot(e.x - actor.x, e.y - actor.y),
            )
            if self.rumble.active:
                for c in ordered:
                    if not self.match.is_busy(c) and self.rumble.try_start_rope_elim(actor, c, self.ring, sfx, match=self.match):
                        self.callouts.append(FloatingCallout("OVER THE TOP!!", c.x, c.y - 124.0, (255, 112, 72)))
                        return
            if actor.state in ("rope_run", "rope_rebound"):
                for c in ordered:
                    if self.match.try_running_catch_grapple(actor, c, sfx):
                        return
            for c in ordered:
                if self.match.try_counter_running(actor, c, sfx):
                    self.callouts.append(FloatingCallout("COUNTER!", actor.x, actor.y - 120.0, (255, 228, 72)))
                    return
            for c in ordered:
                if c.state == "corner_stun" and self.match.try_corner_interaction(actor, c, sfx, kind="grapple", stick_y=stick_y, callouts=self.callouts):
                    return
            if self.match_mode == "TAG TEAM" and getattr(actor, "is_legal", True):
                prt = get_partner(actor, self.wrestlers)
                if prt is not None and prt.role == "apron":
                    for c in ordered:
                        if self.match.try_tag_double_team(actor, prt, c, self.ring, sfx, callouts=self.callouts):
                            return
            for c in ordered:
                bias_d = 0.55 if c.state in ("dizzy", "corner_stun") else 0.14
                if self.match.try_grapple(actor, c, sfx, bias=bias_d):
                    return

    def fast_forward_to_player_entry(self, sfx: SoundBank) -> None:
        if not self.rumble.active or self.rumble.player_entered or not self.rumble.queue:
            return
        while self.rumble.queue and not self.rumble.player_entered:
            act_now = self.rumble.active_fighters(self.wrestlers)
            if len(act_now) >= self.rumble.max_active:
                cpu_pool = [w for w in act_now if w.control == "CPU"]
                if cpu_pool:
                    vic = self.rng_hub.sim.choice(cpu_pool)
                    atk_pool = [w for w in act_now if w is not vic]
                    self.rumble.execute_elimination(vic, atk_pool[0] if atk_pool else None, "right", self.wrestlers, self.ring, sfx, self.crowd_fx, self.callouts, self.match_elapsed, match=self.match)
            nxt = self.rumble.pop_next_entrant(self.match_elapsed)
            if nxt is None:
                break
            eno, wid, ctrl = nxt
            self.wrestlers.append(self.spawn_rumble_entrant(eno, wid, ctrl, opening=False))
            self.match_elapsed += self.rumble.interval * 0.75
        sfx.play("buzzer")
        sfx.play_crowd_pop(1.0)
        self.crowd_fx.trigger_pop(1.0)

    def handle_rumble_elim_menu(self, choice: int, sfx: SoundBank, on_loading=None) -> None:
        self.rumble.p1_eliminated_menu = False
        if choice == 0:
            act = [w for w in self.wrestlers if w.role == "active"]
            if act:
                best = min(act, key=lambda w: w.damage)
                best.control = self.rumble.last_human_out
                self.callouts.append(FloatingCallout(f"CONTROLLING {best.name}!", best.x, best.y - 125.0, (255, 224, 72)))
        elif choice == 1:
            self.rumble.spectating = True
        else:
            self.start_match(self.rematch_cfg(), sfx, on_loading=on_loading)

    def step_fixed_tick(
        self,
        sim_tick: int,
        held_p1: tuple[float, float, bool],
        held_p2: tuple[float, float, bool],
        sfx: SoundBank,
        pad2=None,
    ) -> None:
        """Advance the entire simulation by exactly ONE fixed 60 Hz tick (`FIXED_DT = 1/60`)."""
        dt = FIXED_DT
        if sfx is not None and hasattr(sfx, "set_sim_tick"):
            sfx.set_sim_tick(sim_tick)
        active_now, p1, p2, _ = self.resolve_players(pad2=pad2)
        if p1 is None:
            return

        # Snapshot authoritative coordinates before tick for visual-only render interpolation
        for w in self.wrestlers:
            w.snapshot_prev()
        self.ref.snapshot_prev()

        is_tag = (self.match_mode == "TAG TEAM")
        is_ladder = (self.match_mode == "LADDER")
        is_rumble = (self.match_mode == "ROYAL RUMBLE")
        multi_man = ((len(active_now) >= 3) or is_rumble) and not is_tag
        allow_breakup = multi_man or is_tag
        if not self.match.is_victory and not self.rumble.p1_eliminated_menu:
            self.match_elapsed += dt

        due_edges = self.edge_queue.drain_up_to(sim_tick)

        if self.hit_stop > 0.0:
            for edge in due_edges:
                actor = self.edge_actor(edge.player, p1, p2)
                if actor is None:
                    continue
                if edge.btn == "TARGET" or self.match.is_busy(actor) or (is_rumble and self.rumble.elim_for(actor) is not None):
                    self.handle_action(actor, edge.btn, edge.sx, edge.sy, sfx, defer_contest=True)
                else:
                    actor.queue_input(edge.btn, edge.sx, edge.sy)
            self.match.flush_contest_inputs(sfx, self.callouts)
            self.hit_stop = max(0.0, self.hit_stop - dt)
            return

        if not self.rumble.p1_eliminated_menu:
            # 1. Dispatch fresh tick-stamped edges ONCE (+ additive 2-tick A+B arcade Run chord) & flush contests!
            same_tick_ab: dict[str, set[str]] = {}
            for edge in due_edges:
                if edge.btn in ("A", "B"):
                    same_tick_ab.setdefault(edge.player, set()).add(edge.btn)
            chord_consumed: set[str] = set()
            for edge in due_edges:
                actor = self.edge_actor(edge.player, p1, p2)
                if actor is None:
                    continue
                self.telemetry.input_response_ticks.append(max(0, sim_tick - edge.tick))
                if edge.player in chord_consumed and edge.btn in ("A", "B"):
                    continue
                # Additive arcade 2-button A+B Run/Corner chord (same tick or within <= 2 ticks; Y button unchanged!)
                if (
                    edge.btn in ("A", "B")
                    and not self.match.is_victory
                    and not self.match.is_busy(actor)
                    and not (is_rumble and self.rumble.is_in_elim(actor))
                    and actor.role == "active"
                    and not actor.outside_ring
                    and actor.ring_zone == "ring"
                ):
                    has_downed_near = any(
                        actor.near_downed(e) and not self.match.is_busy(e)
                        for e in active_enemies(actor, self.wrestlers)
                        if e.outside_ring == actor.outside_ring
                    )
                    if not has_downed_near:
                        if same_tick_ab.get(edge.player) == {"A", "B"} and actor.state in ("idle", "walk", "run", "block"):
                            chord_consumed.add(edge.player)
                            self._chord_recent.pop(edge.player, None)
                            actor.trigger_rope_or_corner(edge.sx, self.ring, sfx, stick_y=edge.sy)
                            continue
                        prev_ch = self._chord_recent.get(edge.player)
                        if (
                            prev_ch is not None
                            and prev_ch[0] != edge.btn
                            and 0 < (sim_tick - prev_ch[1]) <= 2
                            and actor.state in ("punch", "kick")
                            and actor.state_time <= 2.5 * FIXED_DT
                            and not actor.attack_has_hit
                            and not actor.attack_momentum
                        ):
                            self._chord_recent.pop(edge.player, None)
                            actor.start_state("idle")
                            sx_use = edge.sx if abs(edge.sx) > 0.25 else prev_ch[2]
                            actor.trigger_rope_or_corner(sx_use, self.ring, sfx, stick_y=edge.sy)
                            continue
                        if actor.state in ("idle", "walk", "run", "block"):
                            self._chord_recent[edge.player] = (edge.btn, sim_tick, edge.sx)
                self.handle_action(actor, edge.btn, edge.sx, edge.sy, sfx, defer_contest=True)
            self.match.flush_contest_inputs(sfx, self.callouts)

            # 2. Consume valid context-safe buffered inputs
            for actor in self.wrestlers:
                actor.has_ladder = (is_ladder and self.ladder.state == "carried" and self.ladder.carrier is actor)
                if (
                    actor.buf_btn
                    and actor.buf_ticks > 0
                    and actor.post_interaction_grace_ticks <= 0
                    and actor.can_act()
                    and not self.match.is_busy(actor)
                    and not self.rumble.is_in_elim(actor)
                ):
                    btn_fire, bsx, bsy = actor.buf_btn, actor.buf_sx, actor.buf_sy
                    actor.clear_buffer()
                    self.handle_action(actor, btn_fire, bsx, bsy, sfx, from_buffer=True)

            # 3. Gather continuous held movement & guard controls — CPU routes ALL actions through handle_action!
            controls: list[tuple[float, float, bool]] = []
            cpu_actions: list[tuple[Wrestler, str, float, float]] = []
            for w in self.wrestlers:
                if w.control == "P1":
                    controls.append(held_p1)
                elif w.control == "P2":
                    controls.append(held_p2)
                elif w.control in ("P3", "P4"):
                    controls.append(self.held_extra.get(w.control, (0.0, 0.0, False)))
                elif self.match_mode == "TRAINING":
                    if self.training_dummy_mode == "STATIONARY":
                        controls.append((0.0, 0.0, False))
                    elif self.training_dummy_mode == "GUARD":
                        controls.append((0.0, 0.0, True))
                    else:
                        dec = decide_ai(
                            w, self.wrestlers, self.match, self.ring, dt,
                            difficulty=self.ai_difficulty, tag_corner_in=TAG_CORNER_IN, rng=self.rng_hub.sim, ref=self.ref,
                            action_director=getattr(self, "action_director", None),
                        )
                        controls.append((dec.move_x, dec.move_y, dec.blocking))
                        if dec.btn:
                            cpu_actions.append((w, dec.btn, dec.stick_x, dec.stick_y))
                else:
                    dec = decide_ai(
                        w, self.wrestlers, self.match, self.ring, dt,
                        difficulty=self.ai_difficulty,
                        ladder=self.ladder if is_ladder else None,
                        belt=self.belt if is_ladder else None,
                        rumble=self.rumble if is_rumble else None,
                        tag_corner_in=TAG_CORNER_IN,
                        rng=self.rng_hub.sim,
                        ref=self.ref,
                        action_director=getattr(self, "action_director", None),
                    )
                    if w.free_facing:
                        act_w = sim_ai.act_for(w, w.target, self.match_elapsed) if w.target is not None else 2
                        if (
                            act_w == 1
                            and 0.15 <= self.match_elapsed < 1.55
                            and w.target is not None
                            and not w.outside_ring
                            and not w.target.outside_ring
                            and str(w.state).lower() == "idle"
                            and str(w.target.state).lower() == "idle"
                            and dec.btn in ("X", "A", "B", "GRAPPLE", "PUNCH", "KICK")
                        ):
                            dec.btn = None
                        sim_ai.pace_after(w, dec, act_w, self.rng_hub.sim)
                        fmx, fmy = sim_ai.feel_out_motion(w, w.target, dec, act_w)
                        controls.append((fmx, fmy, dec.blocking))
                    else:
                        controls.append((dec.move_x, dec.move_y, dec.blocking))
                    if dec.btn:
                        cpu_actions.append((w, dec.btn, dec.stick_x, dec.stick_y))
            if cpu_actions:
                for cw, cbtn, csx, csy in cpu_actions:
                    self.handle_action(cw, cbtn, csx, csy, sfx, defer_contest=True)
                self.match.flush_contest_inputs(sfx, self.callouts)

            if self.sim_style == SIM3D:
                self.match.elapsed_s = self.match_elapsed
                if int(self.match_elapsed / 10.0) > getattr(self, "_sim_sample_i", -1):
                    self._sim_sample_i = int(self.match_elapsed / 10.0)
                    if len(self.wrestlers) >= 2:
                        self.match.sim_log.append({"kind": "sample", "t": self.match_elapsed,
                                                   "dmg": (self.wrestlers[0].damage, self.wrestlers[1].damage)})
                if self.match.is_victory and getattr(self.match, "sim_rating", None) is None:
                    self.match.sim_rating = sim_rating.rate(self.match.sim_log, self.match_elapsed)

            # 4. Ring-out count (Singles & Gauntlet only, honoring custom countout_enabled!)
            if self.rules.countout_enabled and self.match_mode in ("SINGLES", "GAUNTLET") and not self.match.is_victory and p2 is not None and (p1.outside_ring or p2.outside_ring):
                self.match.ringout_timer += dt
                ro_limit, ro_step = (RINGOUT_LIMIT_SIM3D, RINGOUT_STEP_SIM3D) if self.sim_style == SIM3D else (10, 1.15)
                self.match.ringout_limit = ro_limit
                new_ro = int(self.match.ringout_timer / ro_step)
                if new_ro > self.match.ringout_count:
                    self.match.ringout_count = new_ro
                    if self.match.ringout_count < ro_limit:
                        sfx.play("ringout_urgent" if self.match.ringout_count >= ro_limit - 2 else "ringout_tick")
                    else:
                        sfx.play_bell_finish()
                        sfx.set_mode("victory")
                        if p1.outside_ring and not p2.outside_ring:
                            self.match.finalize_victory(p2, p1, f"COUNT-OUT!  {p2.name} WINS!", self.wrestlers, sfx, elapsed=self.match_elapsed, reason="countout")
                        elif p2.outside_ring and not p1.outside_ring:
                            self.match.finalize_victory(p1, p2, f"COUNT-OUT!  {p1.name} WINS!", self.wrestlers, sfx, elapsed=self.match_elapsed, reason="countout")
                        else:
                            self.match.finalize_victory(None, None, "DOUBLE COUNT-OUT!", self.wrestlers, sfx, elapsed=self.match_elapsed, reason="double_countout")
            else:
                self.match.ringout_timer = 0.0
                self.match.ringout_count = 0

            # 5. Paired interactions (grapples, throws, pins, submissions, pull-ups)
            was_vic_before = self.match.is_victory
            pre_throws = [
                (it, it.winner, it.loser, it.move_name, it.impact_fired)
                for it in self.match.interactions
                if not it.done and it.kind == "grapple" and it.phase == "throw"
            ] if is_rumble else []
            controls_map = {id(w): ctrl for w, ctrl in zip(self.wrestlers, controls)}
            m_shake_t, m_shake_m = self.match.update(
                dt, self.ring, self.ref, sfx, self.sparks, self.waves, self.dusts, self.callouts, self.trails, self._spawn_slam_fx,
                wrestlers=self.wrestlers, crowd_fx=self.crowd_fx, controls_map=controls_map, elapsed=self.match_elapsed,
            )
            # Royal Rumble: Heavy throws / finishers impacting right against the ropes toss weakened foes OVER THE TOP!
            if is_rumble and pre_throws and not self.match.is_victory:
                for it_th, w_th, v_th, mv_th, was_imp in pre_throws:
                    if not was_imp and it_th.impact_fired and w_th is not None and v_th is not None and v_th.role == "active":
                        is_fin_th = mv_th in MOVE_DEFS and MOVE_DEFS[mv_th].get("tier") == "finisher"
                        side_th = self.rumble.check_knockback_elim(v_th, w_th, self.ring, heavy=True, is_finisher=is_fin_th)
                        if side_th is not None:
                            self.rumble.execute_elimination(
                                v_th, w_th, side_th, self.wrestlers, self.ring, sfx, self.crowd_fx, self.callouts, self.match_elapsed, match=self.match,
                            )
            if self.match.is_victory and not was_vic_before:
                self.telemetry.match_end_time = self.match_elapsed
            if m_shake_t > 0.0:
                imp_actors = getattr(self.match, "last_impact_actors", ())
                imp_fin = getattr(self.match, "last_impact_is_finisher", False)
                if m_shake_m >= 14.0:
                    self.apply_impact_feedback("table_break", sim_tick=sim_tick, outside_ring=True, actors=imp_actors, multi_man=multi_man)
                elif m_shake_m >= 9.0:
                    self.apply_impact_feedback(
                        "throw_finisher" if imp_fin else "throw_heavy",
                        sim_tick=sim_tick,
                        outside_ring=True,
                        actors=imp_actors,
                        multi_man=multi_man,
                    )
                else:
                    self.shake_timer = max(self.shake_timer, m_shake_t)
                    self.shake_mag = max(self.shake_mag, m_shake_m)
                    if m_shake_m >= 6.0:
                        self.crowd_fx.trigger_pop(0.65)

            # 6. Per-wrestler kinematics & unified target policy
            for w, (mx, my, blk) in zip(self.wrestlers, controls):
                if is_rumble and self.rumble.is_in_elim(w):
                    continue
                prev_st_w = w.state
                prev_st_time_w = w.state_time
                prev_hit_var_w = w.hit_reaction_variant
                had_landed_w = bool(w.attack_has_hit or w.attack_hit_ids)
                tgt = resolve_target(w, self.wrestlers, self.match, stick_x=mx, stick_y=my)
                if w.update(dt, mx, my, blk, tgt, self.ring, sfx):
                    is_heavy_lariat_land = (prev_hit_var_w == "lariat_spin")
                    self.waves.append(Shockwave(w.x, w.y, heavy=is_heavy_lariat_land))
                    if not w.outside_ring:
                        self.mat_ripples.append(MatRipple(w.x, w.y, heavy=is_heavy_lariat_land))
                    spawn_dust_burst(self.dusts, w.x, w.y, heavy=is_heavy_lariat_land, fx_rng=self.rng_hub.fx)
                    if is_heavy_lariat_land and not w.outside_ring:
                        self.ring.trigger_mat_bounce(115.0)
                    self.crowd_fx.trigger_pop(0.55 if is_heavy_lariat_land else 0.35)
                    self.shake_timer, self.shake_mag = (0.19, 9.0) if is_heavy_lariat_land else (0.16, 7.5)
                if w._turn_dust_pending:
                    w._turn_dust_pending = False
                    if not w.outside_ring and not self.reduced_motion and self.effects_enabled:
                        fdir_t = 1.0 if w.facing == "R" else -1.0
                        self.dusts.append(DustPuff(w.x - fdir_t * 8.0, w.y, -fdir_t * 42.0, -6.0, size=6.0))
                        self.dusts.append(DustPuff(w.x + fdir_t * 6.0, w.y + 2.0, fdir_t * 28.0, 5.0, size=5.0))
                if prev_st_w in ("punch", "kick", "stomp", "elbow_drop", "knee_drop", "leg_drop", "fist_drop") and w.state == "idle" and not had_landed_w:
                    self.telemetry.strikes_whiffed += 1
                mat_work.pull_up(w, self.wrestlers)
                missed = mat_work.rolled_clear(w, prev_st_w, had_landed_w, self.wrestlers)
                if missed is not None:                    # WRC48: nobody under him
                    self.callouts.append(FloatingCallout("ROLLS AWAY!", missed.x, missed.y - 96.0, (112, 232, 255)))
                    self.crowd_fx.trigger_pop(0.45)
                if prev_st_w == "down" and w.state == "getup":
                    self.telemetry.down_durations.append(prev_st_time_w)
                if w.rumble_rope_crash_side:
                    rc_side = w.rumble_rope_crash_side
                    w.rumble_rope_crash_side = ""
                    if is_rumble and not self.match.is_victory and w.role == "active":
                        self.rumble.execute_elimination(
                            w, w.last_attacker, rc_side, self.wrestlers, self.ring, sfx, self.crowd_fx, self.callouts, self.match_elapsed, match=self.match,
                        )
                if w.cage_hit_event:
                    w.cage_hit_event = False
                    self.sparks.append(HitSpark(w.x, w.y - 68.0, heavy=True, guard=True))
                    self.callouts.append(FloatingCallout("INTO THE STEEL!!", w.x, w.y - 118.0, (118, 198, 255)))
                    self.crowd_fx.trigger_pop(0.65)
                    self.shake_timer, self.shake_mag = 0.18, 9.5

                if self.ring.steel_cage and self.rules.win_cage_escape and not self.match.is_victory:
                    if w.state == "cage_top" and my < -0.25 and not cage_escape.is_out(w):
                        w.cage_escape_prog = min(1.0, w.cage_escape_prog + 0.34 * dt)
                        if w.cage_escape_prog >= 1.0:
                            cage_escape.over_the_top(self, w, sfx)
                    cage_escape.step(self, w, dt, sfx)

                if is_ladder and not self.match.is_victory:
                    if w.state == "ladder_top" and self.ladder.under_belt() and my < -0.25 and self.ladder.other_climber(w) is None:
                        self.belt.unhook_prog = min(1.0, self.belt.unhook_prog + 0.28 * dt)
                        self.belt.pulse_sway(math.sin(w.anim_time * 10.0) * 1.6 * dt)
                        sfx.play("belt_chain", x=BELT_WORLD_X, volume=0.72)
                    if self.ladder.state == "standing" and w.state in ("rope_run", "rope_rebound", "fall") and not w.outside_ring:
                        if math.hypot(w.x - self.ladder.x, w.y - self.ladder.y) <= 58.0:
                            launched = self.ladder.tip_over(1.0 if w.vx >= 0 else -1.0, self.ring, sfx, self.belt)
                            self.shake_timer, self.shake_mag = 0.22, 10.5
                            self.crowd_fx.trigger_pop(0.95)
                            self.callouts.append(FloatingCallout("LADDER CRASH!!", self.ladder.x, self.ladder.y - 135.0, (255, 112, 72)))
                            if launched:
                                self.match.flash_banner("CRASH INTO THE LADDER!!", 1.2)

            if is_ladder:
                self.ladder.update(dt, self.ring, sfx)
                self.belt.update(dt)
                if not self.match.is_victory and not self.belt.taken and self.belt.unhook_prog >= 1.0:
                    winner_cl = next((c for c in (self.ladder.climber_left, self.ladder.climber_right) if c is not None and c.state == "ladder_top"), None)
                    if winner_cl is not None:
                        self.belt.taken = True
                        sfx.play_bell_finish()
                        sfx.play_crowd_pop(1.0)
                        sfx.set_mode("victory")
                        self.match.finalize_victory(
                            winner_cl, None, f"LADDER MATCH WINNER!!  {winner_cl.name} GRABS THE GOLD!!",
                            self.wrestlers, sfx, elapsed=self.match_elapsed, reason="ladder",
                        )
                        self.crowd_fx.trigger_pop(1.0)
                        self.shake_timer, self.shake_mag = 0.22, 9.0

            if is_rumble and not self.match.is_victory:
                nxt_ent = self.rumble.update(
                    dt, self.wrestlers, self.ring, sfx, self.crowd_fx, self.callouts, self.match_elapsed,
                    ai_difficulty=self.ai_difficulty, match=self.match,
                )
                if nxt_ent is not None:
                    eno, wid, ctrl = nxt_ent
                    self.wrestlers.append(self.spawn_rumble_entrant(eno, wid, ctrl, opening=False))
                if self.rumble.remaining_total(self.wrestlers) == 1:
                    survivors = self.rumble.active_fighters(self.wrestlers)
                    if survivors:
                        win_r = survivors[0]
                        self.rumble.active_elims.clear()
                        self.rumble.p1_eliminated_menu = False
                        sfx.play_bell_finish()
                        sfx.play_crowd_pop(1.0)
                        sfx.set_mode("victory")
                        self.match.finalize_victory(
                            win_r, None, f"ROYAL RUMBLE WINNER!!  {win_r.name}!!",
                            self.wrestlers, sfx, elapsed=self.match_elapsed, reason="rumble",
                        )
                        self.crowd_fx.trigger_pop(1.0)

            if is_tag:
                pin_now = self.match.active_pin_or_sub()
                ai_prof = get_ai_profile(self.ai_difficulty)
                if self.match.is_victory and self.match.winner is not None:
                    win_prt = get_partner(self.match.winner, self.wrestlers)
                    if win_prt is not None and win_prt.state != "celebrate":
                        win_prt.start_state("celebrate")
                        self.match.flash_banner(f"TEAM VICTORY!!  {self.match.winner.name} & {win_prt.name} WIN!!", 99.0)
                else:
                    for w in self.wrestlers:
                        if w.role == "apron" and w.control == "CPU" and w.save_cooldown <= 0.0:
                            prt = get_partner(w, self.wrestlers)
                            if pin_now is not None and pin_now.victim is prt:
                                w.save_react_timer += dt
                                delay = (ai_prof.pin_save_delay_s + 0.95) if (prt is not None and prt.finisher_stun_timer > 0.0) else ai_prof.pin_save_delay_s
                                if w.free_facing:      # WRC45: he is in the ring when he always was: he sets off sooner
                                    delay = max(0.12, delay - ring_cross.STEP_S / RUN_IN_RATE)
                                if w.save_react_timer >= delay:
                                    w.save_react_timer = 0.0
                                    w.role = "active"
                                    w.is_legal = False
                                    w.save_runin_timer = 5.0
                                    w.returning_to_apron = False
                                    if w.free_facing:
                                        ring_cross.step_in(w, RUN_IN_RATE)
                                    else:
                                        w.x, w.y = TAG_CORNER_IN[w.team_id]
                                    w.snapshot_prev()
                                    sfx.play("partner_save", x=w.x)
                                    self.callouts.append(FloatingCallout("PARTNER SAVE!!", w.x, w.y - 122.0, (112, 232, 255)))
                            else:
                                w.save_react_timer = 0.0

                        if not w.is_legal and w.role == "active" and w.state != "ring_cross":
                            w.save_runin_timer -= dt
                            if pin_now is None or pin_now.victim is not get_partner(w, self.wrestlers) or w.save_runin_timer <= 0.0:
                                w.returning_to_apron = True
                            if w.returning_to_apron:
                                cx, cy = TAG_CORNER_IN[w.team_id]
                                at_corner = math.hypot(w.x - cx, w.y - cy) <= 58.0
                                force_back = w.save_runin_timer <= -4.5
                                if (at_corner and not self.match.is_busy(w)) or force_back:
                                    if self.match.is_busy(w):
                                        it_blk = self.match.interaction_for(w)
                                        if it_blk is not None:
                                            it_blk.interrupt(w, sfx, self.callouts, self.match)
                                            self.match.interactions = [it for it in self.match.interactions if not it.done]
                                    ax, ay, afac = TAG_APRON_POS[w.team_id]
                                    was_at = (w.x, w.y)
                                    w.role = "apron"
                                    w.returning_to_apron = False
                                    # WRC39: a CPU partner is good for about three saves; with one for two pins in three, tag matches ran past 8 minutes
                                    w.saves_made = int(w.__dict__.get("saves_made", 0)) + 1
                                    w.save_cooldown = {1: 10.0, 2: 25.0}.get(w.saves_made, 120.0) if w.control == "CPU" else 10.0
                                    w.x, w.y, w.z = ax, ay, 0.0
                                    w.vx = w.vy = w.vz = 0.0
                                    w.facing = afac
                                    if getattr(w, "free_facing", False):
                                        w.set_facing_angle(0.0 if afac == "R" else math.pi)
                                    w.start_state("idle")
                                    if w.free_facing:
                                        _tag_out(w, was_at)
                                    w.snapshot_prev()

            self.trail_tick += dt
            if self.trail_tick >= 0.032:
                self.trail_tick = 0.0
                for w in self.wrestlers:
                    if w.role == "active" and w.damage >= 70.0 and w.state in ("idle", "walk", "getup"):
                        w.exhaust_sweat_cd -= 0.032
                        if w.exhaust_sweat_cd <= 0.0:
                            w.exhaust_sweat_cd = 0.65
                            spawn_sweat_burst(self.sweats, w.x, w.y - 104.0 * w.standing_h, 1.0 if w.facing == "R" else -1.0, heavy=False)
                    if w.state in ("rope_run", "rope_rebound", "dive") or (w.state in ("punch", "kick") and w.attack_momentum):
                        fr, fx = w.current_frame()
                        d_sc = self.ring.y_depth_scale(w.y, outside_ring=w.outside_ring)
                        if abs(d_sc - 1.0) > 0.015:
                            fr = pygame.transform.scale(fr, (max(4, int(round(fr.get_width() * d_sc))), max(4, int(round(fr.get_height() * d_sc)))))
                            fx = int(round(fx * d_sc))
                        if w.state == "dive" or (w.pose_angle % 360 != 0):
                            eff_h = int(round(w.half_h32 * d_sc))
                            tx = int(w.x * 0.5) - fr.get_width() // 2
                            ty = int(w.y * 0.5) - fr.get_height() // 2 - eff_h + 4 - int(w.z * 0.5)
                        else:
                            tx = int(w.x * 0.5) - fx
                            ty = int(w.y * 0.5) - fr.get_height() + 4 - int(w.z * 0.5)
                        self.trails.append(MotionTrail(fr, tx, ty, w.color, alpha=115))

            pin_it = self.match.active_pin_or_sub()
            if self.match.is_victory:
                ref_mode, rax, ray = "victory", (self.match.winner.x if self.match.winner else 640.0), (self.match.winner.y if self.match.winner else 350.0)
            elif pin_it is not None:
                rax, ray = pin_it.anchor_x, pin_it.anchor_y
                if hasattr(pin_it, "ref_xy"):        # WRC8.2: the held man, in world coordinates
                    pin_it._ref_world_xy = None
                    rax, ray = pin_it.ref_xy()
                ref_mode = pin_it.kind
            elif self.match.ringout_count > 0:
                out_w = next((w for w in self.wrestlers if w.outside_ring and w.role == "active"), None)
                ref_mode = "count_out"
                rax = out_w.x if out_w is not None else 640.0
                ray = out_w.y if out_w is not None else 440.0
            else:
                ref_mode, rax, ray = "none", 640.0, 350.0
            self.ref.update(dt, self.wrestlers, ref_mode, rax, ray, self.ring)

            col_st, col_sm = resolve_all_collisions(
                self.wrestlers,
                self.match,
                self.rumble.active_elims if is_rumble else [],
                self.ring,
                self.ref,
                self.ladder if is_ladder else None,
                sfx,
                self.sparks,
                self.waves,
                self.dusts,
                self.crowd_fx,
                self.callouts,
                dt,
                allow_auto_lockup=(not is_ladder and self.match_mode != "TRAINING"),
                fx_factory=self._spawn_slam_fx,
                spark_cls=HitSpark,
                pair_tracker=self.pair_contacts,
            )
            if self.sim_style == SIM3D:
                sim_bodies.keep_off_downed(self.wrestlers, self.ring)   # no standing inside a downed body
                for _w in self.wrestlers:
                    if _w.control != "CPU" and getattr(_w, "post_move_beat", 0.0) > 0.0:
                        _w.post_move_beat = max(0.0, _w.post_move_beat - dt)
                    if getattr(_w, "sell_since", None) is not None:
                        _w.sell_since += dt
            if col_sm > self.shake_mag or self.shake_timer <= 0.0:
                if col_st > 0.0:
                    self.shake_timer, self.shake_mag = col_st, col_sm

            # Phase 2 Simultaneous Swept Contact Collection & Symmetric Resolution (Zero P1 Array-Order Bias!)
            if not self.match.is_victory:
                accepted_hits, mutual_trades = collect_and_filter_strikes(
                    self.wrestlers, self.match, allow_busy_breakup=allow_breakup
                )
                # Snapshot attacker metadata BEFORE mutating ANY defender so mutual trades stay 100% symmetric!
                hit_meta = [
                    (
                        c,
                        c.attacker.has_chair,
                        c.attacker.weapon_kind,
                        c.attacker.has_ladder,
                        c.attacker.ladder_dive,
                        c.attacker.cage_dive,
                        c.attacker.state,
                        c.attacker.facing,
                        c.attacker.momentum,
                        c.defender.state,
                    )
                    for c in accepted_hits
                ]
                announced_trades: set[tuple[int, int]] = set()
                for c, had_chair, had_wpn_kind, had_ladder, was_lad_dive, was_cage_dive, atk_state, atk_facing, atk_mom, def_state_pre in hit_meta:
                    attacker = c.attacker
                    defender = c.defender
                    # Commit hit once through check_attack_hit (keeps hooks & single-hit guards authoritative!)
                    hit_kind, heavy = attacker.check_attack_hit(
                        defender,
                        allow_busy_breakup=allow_breakup,
                        precomputed=(c.hit_kind, c.heavy, c.is_sweep),
                    )
                    if not hit_kind:
                        continue
                    if hit_kind == "breakup":
                        if self.match.try_breakup(attacker, defender, sfx, self.callouts):
                            attacker.impact_hold_timer = resolve_action_manifest(attacker).impact_hold_s
                            self.sparks.append(HitSpark((attacker.x + defender.x) * 0.5, defender.y - 60.0, heavy=True))
                            self.apply_impact_feedback("breakup", sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                    elif hit_kind == "strike" and not self.match.is_busy(defender):
                        if is_rumble and self.rumble.is_in_elim(defender):
                            el_hit = self.rumble.elim_for(defender)
                            if el_hit is not None:
                                el_hit.assist_push(0.24 if defender is el_hit.victim else -0.24)
                                self.sparks.append(HitSpark(defender.x, defender.y - 78.0, heavy=True))
                                sfx.play("punch_2", x=defender.x)
                            continue
                        if (
                            atk_state == "dive"
                            and not was_cage_dive
                            and not was_lad_dive
                            and def_state_pre in ("idle", "walk", "block")
                            and defender.damage < 65.0
                        ):
                            catch_p = 0.88 if def_state_pre == "block" else 0.42
                            if self.rng_hub.sim.random() < catch_p and self.match.try_midair_catch(defender, attacker, sfx, self.callouts):
                                self.apply_impact_feedback("midair_catch", sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                                continue

                        ad = getattr(self, "action_director", None)
                        if ad is not None and ad.reversals.consume_strike_reversal(self, defender, attacker, sfx):
                            self.callouts.append(FloatingCallout("REVERSAL!!", defender.x, defender.y - 128.0, (255, 224, 72)))
                            self.apply_impact_feedback("parry", sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                            continue
                        is_kick = (atk_state == "kick")
                        was_corner = (def_state_pre == "corner_stun")
                        self.telemetry.strikes_landed += 1
                        attacker.impact_hold_timer = resolve_action_manifest(attacker).impact_hold_s
                        kd, blocked, parried, sx, sy = defender.take_hit(attacker, heavy, sfx, is_kick=is_kick)
                        if ad is not None and not blocked and not parried:
                            cat = (
                                "aerial" if (attacker.cage_dive or attacker.ladder_dive or attacker.state == "dive") else (
                                    "running" if attacker.attack_momentum else ("kick" if is_kick else "punch")
                                )
                            )
                            v_mult = ad.variety.record_and_multiplier(attacker, cat)
                            bonus_m = (v_mult - 1.0) * 3.0 + (2.2 if ad.pacing.has_fighting_spirit(attacker) else 0.0)
                            if abs(bonus_m) > 0.05:
                                attacker.add_momentum(bonus_m)
                        for tw in (defender, attacker):
                            t_tag = getattr(tw, "_pending_trait_callout", "")
                            if t_tag:
                                tw._pending_trait_callout = ""
                                self.callouts.append(FloatingCallout(t_tag, tw.x, tw.y - 134.0, (255, 224, 72)))
                                if t_tag in ("HULK UP!!", "WARRIOR RUSH!!", "NEVER GIVE UP!!", "FIGHTING SURGE!!"):
                                    self.match.flash_banner(f"{tw.name} — {t_tag}", 1.35)
                                    self.crowd_fx.trigger_pop(0.95)
                                    self.telemetry.comeback_surges += 1
                                    self.telemetry.record_moment(f"{tw.name} IGNITES {t_tag}", 84)
                                    self.commentary.trigger("comeback", a=tw.name, move=t_tag, priority=86, crowd_fx=self.crowd_fx, a_align=getattr(tw, "alignment", "face"))
                                    self.atmosphere.add_heat(22.0)
                        self.sparks.append(HitSpark(sx, sy, heavy=(heavy or kd or parried) and not (blocked and not parried), guard=blocked))
                        self.smears.append(StrikeSmear(sx, sy, atk_facing, attacker.color, kind="kick" if is_kick else "punch"))

                        pk_trade = canonical_pair_key(attacker, defender)
                        if pk_trade in mutual_trades and pk_trade not in announced_trades:
                            announced_trades.add(pk_trade)
                            self.callouts.append(FloatingCallout("DOUBLE HIT!!", sx, sy - 34.0, (255, 228, 92)))

                        if parried:
                            self.callouts.append(FloatingCallout("PERFECT PARRY!", defender.x, defender.y - 126.0, (112, 244, 196)))
                            self.apply_impact_feedback("parry", sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                        elif blocked:
                            self.callouts.append(FloatingCallout("GUARD!", defender.x, defender.y - 122.0, (112, 206, 255)))
                            self.apply_impact_feedback("guard", sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                        else:
                            fdir = 1.0 if atk_facing == "R" else -1.0
                            spawn_sweat_burst(self.sweats, sx, sy, fdir, heavy=heavy or kd)
                            had_any_wpn = bool(had_chair or had_wpn_kind)
                            if had_any_wpn and self.rules.dq_enabled and self.match_mode in ("SINGLES", "TAG TEAM") and self.ref.is_watching(attacker.x, attacker.y):
                                w_cnt = self.ref.dq_warnings.get(id(attacker), 0) + 1
                                self.ref.dq_warnings[id(attacker)] = w_cnt
                                sfx.play("ref_whistle", x=self.ref.x)
                                sfx.play("crowd_boo")
                                if w_cnt >= 2:
                                    sfx.play_bell_finish()
                                    sfx.set_mode("victory")
                                    self.match.finalize_victory(
                                        defender, attacker, f"DISQUALIFICATION!!  {defender.name} WINS!",
                                        self.wrestlers, sfx, elapsed=self.match_elapsed, reason="dq",
                                    )
                                    self.callouts.append(FloatingCallout("DQ!! WEAPON IN FRONT OF REF!", attacker.x, attacker.y - 135.0, (255, 86, 72)))
                                else:
                                    self.match.flash_banner("REF WARNING! NO WEAPONS!!", 1.15)
                                    self.callouts.append(FloatingCallout("REF WARNING (1/2)!", self.ref.x, self.ref.y - 110.0, (255, 198, 72)))
                            elim_side = self.rumble.check_knockback_elim(defender, attacker, self.ring, heavy=kd, is_finisher=(atk_mom == 0.0 and defender.finisher_stun_timer > 0.0)) if is_rumble else None
                            if elim_side is not None:
                                self.rumble.execute_elimination(defender, attacker, elim_side, self.wrestlers, self.ring, sfx, self.crowd_fx, self.callouts, self.match_elapsed, match=self.match)
                            elif was_lad_dive:
                                self.callouts.append(FloatingCallout("LADDER SPLASH!!", sx, sy - 34.0, (255, 224, 72)))
                            elif had_ladder:
                                self.callouts.append(FloatingCallout("LADDER BASH!!", sx, sy - 32.0, (226, 236, 255)))
                            elif had_wpn_kind == "kendo_stick":
                                self.callouts.append(FloatingCallout("KENDO CRACK!!", sx, sy - 30.0, (252, 214, 112)))
                                self.commentary.trigger("weapon_hit", a=attacker.name, b=defender.name, move="KENDO STICK", priority=74, crowd_fx=self.crowd_fx)
                                self.atmosphere.add_heat(14.0)
                            elif had_wpn_kind == "bell_hammer":
                                self.callouts.append(FloatingCallout("RING BELL SHOT!!", sx, sy - 32.0, (255, 224, 68)))
                                self.commentary.trigger("weapon_hit", a=attacker.name, b=defender.name, move="RING BELL HAMMER", priority=82, crowd_fx=self.crowd_fx)
                                self.atmosphere.add_heat(18.0)
                            elif had_chair:
                                tag_c = "DIRTY CHAIR SHOT!!" if self.ref.is_bumped else "CHAIR SHOT!!"
                                self.callouts.append(FloatingCallout(tag_c, sx, sy - 30.0, (255, 112, 72)))
                                self.commentary.trigger("weapon_hit", a=attacker.name, b=defender.name, move="STEEL CHAIR", priority=78, crowd_fx=self.crowd_fx)
                                self.atmosphere.add_heat(16.0)
                            elif defender.state == "dizzy":
                                self.callouts.append(FloatingCallout("DAZED!!", defender.x, defender.y - 126.0, (255, 224, 72)))
                            elif was_corner and not kd:
                                self.callouts.append(FloatingCallout("CORNER BEATDOWN!", sx, sy - 28.0, (255, 212, 76)))
                            elif is_kick and attacker.attack_momentum:
                                rk_lbl = "DROPKICK!" if can_use_dropkick(attacker.weight_class, attacker.speed_mult) else "BODY BLOCK!!"
                                self.callouts.append(FloatingCallout(rk_lbl, sx, sy - 26.0, (255, 232, 92)))
                            elif is_kick and attacker.strike_variant in ("big_boot", "big_boot_running"):
                                bb_lbl = attacker.strike_flavor.get("kick") or "BIG BOOT!!"
                                self.callouts.append(FloatingCallout(bb_lbl, sx, sy - 28.0, (255, 212, 76)))
                            elif atk_state == "punch" and attacker.attack_momentum and attacker.strike_flavor.get("running_punch"):
                                self.callouts.append(FloatingCallout(attacker.strike_flavor["running_punch"], sx, sy - 26.0, (255, 224, 92)))
                            elif atk_state == "punch" and attacker.attack_momentum and attacker.strike_variant == "lariat_heavy":
                                self.callouts.append(FloatingCallout("POWERHOUSE LARIAT!!", sx, sy - 28.0, (255, 198, 72)))
                            elif atk_state == "punch" and heavy and attacker.strike_flavor.get("haymaker"):
                                self.callouts.append(FloatingCallout(attacker.strike_flavor["haymaker"], sx, sy - 26.0, (255, 218, 86)))
                            elif is_kick and attacker.strike_flavor.get("kick"):
                                self.callouts.append(FloatingCallout(attacker.strike_flavor["kick"], sx, sy - 26.0, (255, 218, 86)))
                            elif atk_state == "punch" and attacker.strike_flavor.get("punch"):
                                self.callouts.append(FloatingCallout(attacker.strike_flavor["punch"], sx, sy - 26.0, (255, 224, 92)))
                            elif kd and pk_trade not in mutual_trades:
                                self.callouts.append(FloatingCallout("BIG BOOT!" if is_kick else "CRUSHED!", sx, sy - 26.0, (255, 212, 76)))
                            preset_k = "knockdown" if (kd or defender.state == "dizzy") else ("heavy_strike" if heavy else "light_strike")
                            self.apply_impact_feedback(preset_k, sim_tick=sim_tick, actors=(attacker, defender), multi_man=multi_man)
                            if (
                                self.rules.win_ko
                                and (heavy or kd or atk_state == "dive")
                                and defender.damage >= 100.0
                                and not self.match.is_victory
                                and self.match_mode not in ("ROYAL RUMBLE", "LADDER", "TRAINING")
                            ):
                                self.telemetry.record_moment(f"{attacker.name} SCORES A DEVASTATING KNOCKOUT!!", 88)
                                self.match.record_fall_or_victory(
                                    attacker, defender, f"KNOCKOUT!!  {attacker.name} WINS BY KO!",
                                    self.wrestlers, sfx, elapsed=self.match_elapsed, reason="ko",
                                )
                    elif hit_kind == "stomp" and not self.match.is_busy(defender):
                        self.telemetry.strikes_landed += 1
                        attacker.impact_hold_timer = resolve_action_manifest(attacker).impact_hold_s
                        sx, sy = defender.take_stomp(attacker, sfx)
                        self.sparks.append(HitSpark(sx, sy, heavy=False))
                        self.waves.append(Shockwave(defender.x, defender.y, heavy=False))
                        spawn_dust_burst(self.dusts, defender.x, defender.y, heavy=False, fx_rng=self.rng_hub.fx)
                        self.apply_impact_feedback("stomp", sim_tick=sim_tick, outside_ring=defender.outside_ring, actors=(attacker, defender), multi_man=multi_man)
                    elif hit_kind == "ground_drop" and not self.match.is_busy(defender):
                        self.telemetry.strikes_landed += 1
                        attacker.impact_hold_timer = resolve_action_manifest(attacker).impact_hold_s
                        is_leg_d = (attacker.state == "leg_drop")
                        is_fist_d = (attacker.state == "fist_drop")
                        is_elbow = (attacker.state == "elbow_drop")
                        sx, sy = defender.take_ground_drop(attacker, heavy=(is_elbow or is_leg_d), sfx=sfx)
                        self.sparks.append(HitSpark(sx, sy, heavy=(is_elbow or is_leg_d)))
                        self.waves.append(Shockwave(defender.x, defender.y, heavy=(is_elbow or is_leg_d)))
                        spawn_dust_burst(self.dusts, defender.x, defender.y, heavy=(is_elbow or is_leg_d), fx_rng=self.rng_hub.fx)
                        if is_leg_d and not defender.outside_ring:
                            self.ring.trigger_mat_bounce(72.0)
                        gd_lbl = (
                            "LEG DROP!" if is_leg_d else (
                                "BIONIC FIST DROP!" if is_fist_d else (
                                    "ELBOW DROP!" if is_elbow else "KNEE DROP!"
                                )
                            )
                        )
                        self.callouts.append(FloatingCallout(gd_lbl, sx, sy - 26.0, (255, 224, 86)))
                        self.apply_impact_feedback("ground_drop", sim_tick=sim_tick, outside_ring=defender.outside_ring, actors=(attacker, defender), multi_man=multi_man)

            self.ring.update(dt)
            self.crowd_fx.update(dt, reduced_motion=self.reduced_motion)
            self.commentary.update(dt)
            if hasattr(self.commentary, "tick_psychology"):
                self.commentary.tick_psychology(self, dt)
            self.atmosphere.update(dt)
            self.sparks = [sp for sp in self.sparks if sp.update(dt)]
            self.waves = [wv for wv in self.waves if wv.update(dt)]
            self.trails = [tr for tr in self.trails if tr.update(dt)]
            self.smears = [sm for sm in self.smears if sm.update(dt)]
            self.sweats = [sw for sw in self.sweats if sw.update(dt)]
            self.dusts = [ds for ds in self.dusts if ds.update(dt)]
            self.mat_ripples = [mr for mr in self.mat_ripples if mr.update(dt)]
            self.callouts = [cl for cl in self.callouts if cl.update(dt)]

            active_vis = [w for w in self.wrestlers if w.role == "active"]
            pin_it = self.match.active_pin_or_sub()
            if self.camera_mode == "ARCADE" and not self.reduced_motion and not is_ladder and active_vis:
                if multi_man and len(active_vis) >= 3:
                    p1_t = resolve_target(p1, self.wrestlers, self.match) if p1 is not None else None
                    cluster = [w for w in active_vis if p1 is None or math.hypot(w.x - p1.x, w.y - p1.y) <= 380.0]
                    if p1 is not None and p1 not in cluster:
                        cluster.append(p1)
                    if p1_t is not None and p1_t not in cluster:
                        cluster.append(p1_t)
                    if len(cluster) < 2:
                        cluster = active_vis
                    xs_c = [w.x for w in cluster]
                    ys_c = [w.y for w in cluster]
                    cam_x = 0.5 * (min(xs_c) + max(xs_c))
                    cam_y = 0.5 * (min(ys_c) + max(ys_c)) - 34.0
                    span_x = max(xs_c) - min(xs_c)
                    t_sp = max(0.0, min(1.0, (span_x - 220.0) / 520.0))
                    base_zoom = 1.28 - 0.14 * t_sp
                else:
                    xs_a = [w.x for w in active_vis]
                    ys_a = [w.y for w in active_vis]
                    cam_x = 0.5 * (min(xs_a) + max(xs_a))
                    cam_y = 0.5 * (min(ys_a) + max(ys_a)) - 48.0
                    span_x = max(xs_a) - min(xs_a)
                    t_sp = max(0.0, min(1.0, (span_x - 240.0) / 520.0))
                    base_zoom = 1.14 - 0.12 * t_sp
                if any(w.outside_ring or w.state in ("top_rope", "cage_climb", "cage_top", "dive") for w in active_vis):
                    base_zoom = min(base_zoom, 1.10)
                if pin_it is not None:
                    cam_x = pin_it.anchor_x
                    cam_y = pin_it.anchor_y - 32.0
                    base_zoom = min(1.42, base_zoom + 0.06)
            else:
                cam_x = sum(w.x for w in active_vis) / max(1, len(active_vis))
                cam_y = sum(w.y for w in active_vis) / max(1, len(active_vis)) - 35.0
                base_zoom = (1.05 if multi_man else 1.08) if pin_it is not None else 1.0
            self.camera.update(dt, cam_x, cam_y, base_zoom + self.match.cam_zoom_punch, reduced_motion=self.reduced_motion)

        if self.hit_stop <= 0.0 and self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        # RC3 Iron Man Match Timer & Broadway Time-Limit Draw Enforcement
        if not self.match.is_victory and self.match_mode not in ("ROYAL RUMBLE", "TRAINING"):
            if self.rules.iron_man_mins > 0 and self.match_elapsed >= float(self.rules.iron_man_mins) * 60.0:
                f0 = int(self.match.falls_score.get(0, 0))
                f1 = int(self.match.falls_score.get(1, 0))
                if f0 != f1:
                    w_tid = 0 if f0 > f1 else 1
                    win_w = next((w for w in self.wrestlers if w.team_id == w_tid), p1)
                    lose_w = next((w for w in self.wrestlers if w.team_id != w_tid), p2)
                    sfx.play_bell_finish()
                    sfx.play_crowd_pop(1.0)
                    sfx.set_mode("victory")
                    self.match.finalize_victory(
                        win_w, lose_w, f"IRON MAN WINNER ({f0}-{f1})!!  {win_w.name}!",
                        self.wrestlers, sfx, elapsed=self.match_elapsed, reason="iron_man",
                    )
                elif not self.match.iron_man_overtime:
                    self.match.iron_man_overtime = True
                    sfx.play_crowd_pop(1.0)
                    self.match.flash_banner(f"TIED {f0}-{f1} AT 00:00 — SUDDEN DEATH OVERTIME!! NEXT FALL WINS!", 2.4)
                    self.telemetry.record_moment(f"TIED {f0}-{f1} — SUDDEN DEATH IRON MAN OVERTIME!!", 92)
            elif self.rules.time_limit_mins > 0 and self.rules.iron_man_mins == 0 and self.match_elapsed >= float(self.rules.time_limit_mins) * 60.0:
                sfx.play_bell_finish()
                sfx.play_crowd_pop(0.9)
                sfx.set_mode("victory")
                self.telemetry.record_moment(f"{self.rules.time_limit_mins}-MINUTE BROADWAY TIME-LIMIT DRAW!!", 85)
                self.match.finalize_victory(
                    None, None, f"{self.rules.time_limit_mins}-MIN TIME-LIMIT DRAW!!",
                    self.wrestlers, sfx, elapsed=self.match_elapsed, reason="time_limit_draw",
                )

        # Compute authoritative 5-Star Match Rating once when victory locks in
        if self.match.is_victory and self.last_match_rating is None:
            is_title_b = bool(
                (self.career_meta and self.career_meta.get("is_title_match"))
                or (self.tournament_meta and self.tournament_meta.get("is_final"))
                or (self.ppv_meta and self.ppv_meta.get("is_title"))
                or (self.booking_meta and self.booking_meta.get("is_title"))
                or self.match_mode == "LADDER"
            )
            self.last_match_rating = compute_match_rating(
                self.telemetry,
                self.match_elapsed,
                match_mode=self.match_mode,
                finish_reason=self.telemetry.finish_reason,
                is_title_match=is_title_b,
                participants=max(2, len(self.wrestlers)),
            )
            w_name = self.match.winner.name if self.match.winner is not None else "BOTH COMPETITORS"
            l_name = self.match.loser.name if self.match.loser is not None else ""
            w_align = getattr(self.match.winner, "alignment", "") if self.match.winner is not None else ""
            w_id = getattr(self.match.winner, "roster_id", "") if self.match.winner is not None else ""
            self.commentary.trigger(
                "victory", a=w_name, b=l_name, arena=self.ring_theme, priority=98, cooldown=5.0,
                crowd_fx=self.crowd_fx, a_align=w_align, a_id=w_id,
            )
            self.atmosphere.add_heat(28.0)

        if getattr(self, "action_director", None) is not None:
            self.action_director.step(self, dt, (held_p1[0], held_p1[1]), (held_p2[0], held_p2[1]), sfx)

        # Dynamic WrestleFest YM2151 BGM context (Rumble 0x04 / Danger Climax 0x0B / Standard Match 0x06)
        if sfx is not None and hasattr(sfx, "set_match_bgm_variant") and not self.match.is_victory:
            if is_rumble:
                sfx.set_match_bgm_variant("bgm_rumble")
            elif any(w.role == "active" and w.damage >= 75.0 for w in self.wrestlers):
                sfx.set_match_bgm_variant("bgm_danger")
            else:
                sfx.set_match_bgm_variant("bgm_match")

    def advance_render_frame(
        self,
        raw_dt: float,
        held_p1: tuple[float, float, bool] = (0.0, 0.0, False),
        held_p2: tuple[float, float, bool] = (0.0, 0.0, False),
        sfx: SoundBank | None = None,
        pad2=None,
        held_provider=None,
    ) -> int:
        """Consume render delta into 0..MAX_SUBSTEPS fixed 60 Hz ticks."""
        if getattr(self, "sim_style", CLASSIC) == SIM3D:
            raw_dt *= _SS.SIM3D_TIME_SCALE          # SIM 3D runs its whole match clock ~15% quicker
            raw_dt *= sim_grapple_mod.presentation_time_scale(self)     # RC11 finisher slow-mo
        steps = self.clock.consume_steps(raw_dt)
        if steps <= 0:
            return 0
        start_tick = self.clock.tick - steps
        for i in range(steps):
            sim_tick = start_tick + i + 1
            if held_provider is not None:
                hp1, hp2 = held_provider(sim_tick)
            else:
                hp1, hp2 = held_p1, held_p2
            self.step_fixed_tick(sim_tick, hp1, hp2, sfx, pad2=pad2)
        return steps

    def render_frame_32(
        self,
        fb32: pygame.Surface,
        interp_alpha: float = 1.0,
        pad2=None,
    ) -> tuple[int, int]:
        """Render the complete 640x360 32-bit scene (respecting reduced_motion & effects_enabled) and return (ox, oy)."""
        active_now, p1, _, _ = self.resolve_players(pad2=pad2)
        if p1 is None:
            return 0, 0
        is_tag = (self.match_mode == "TAG TEAM")
        is_ladder = (self.match_mode == "LADDER")
        is_rumble = (self.match_mode == "ROYAL RUMBLE")
        multi_man = ((len(active_now) >= 3) or is_rumble) and not is_tag

        ring = self.ring
        match = self.match
        ladder = self.ladder
        belt = self.belt
        wrestlers = self.wrestlers
        # Reduced-motion suppresses visual mat bounce displacement without changing simulation physics!
        mat_oy = 0.0 if self.reduced_motion else ring.mat_bounce
        saved_mat = ring.mat_bounce
        if self.reduced_motion:
            ring.mat_bounce = 0.0
        try:
            # Multi-plane 2.5D camera parallax offset (zero when reduced_motion is active)
            cam_dx = 0.0 if self.reduced_motion else (self.camera.cx - 640.0)
            cam_dy = 0.0 if self.reduced_motion else (self.camera.cy - 360.0)
            atm_prof = ARENA_ATMOSPHERE_PROFILES.get(self.ring_theme, ARENA_ATMOSPHERE_PROFILES["CLASSIC WWF"])
            rim_col = atm_prof["beams"][0][:3]

            ring.draw_back_32(
                fb32,
                crowd_fx=self.crowd_fx,
                cam_dx=cam_dx,
                cam_dy=cam_dy,
                draw_side_ropes=False,
            )
            ring.draw_cage_back_32(fb32)
            if self.effects_enabled:
                for mr in self.mat_ripples:
                    mr.draw_32(fb32, mat_oy=mat_oy)
                for wv in self.waves:
                    wv.draw_32(fb32)
                for ds in self.dusts:
                    draw_dust_32(ds, fb32)
                for tr in self.trails:
                    tr.draw(fb32)

            in_ring = [w for w in wrestlers if not w.outside_ring and w.role != "eliminated"]
            if is_ladder and ladder.state == "floor_flat":
                ladder.draw_32(fb32, mat_oy=mat_oy)

            # Inter-wrestler proximity Z-occlusion: gently dim closely overlapped back-plane fighters
            occ_in: dict[int, float] = {}
            for wi in in_ring:
                for fg in in_ring:
                    if fg is wi or fg.state == "paired" or wi.state == "paired":
                        continue
                    dy_o = fg.y - wi.y
                    if 2.0 < dy_o < 42.0 and abs(fg.x - wi.x) < 62.0 and abs(fg.z - wi.z) < 48.0:
                        occ_in[id(wi)] = 0.09
                        break

            # Build Y-sorted draw queue; split left/right sloped ropes ONLY at wrestlers near that side
            # so ropes stay 100% seamless with zero slice notches while preserving true 3D rope occlusion!
            draw_items: list[tuple[float, int, object]] = [(self.ref.y, 1, self.ref)]
            for w_in in in_ring:
                draw_items.append((w_in.y, 1, w_in))
            if is_ladder and ladder.state in ("standing", "tipping"):
                draw_items.append((ladder.y, 1, ladder))
            y_span_rope = float(MAT_BL[1] - MAT_TL[1])
            for side_name in ("left", "right"):
                cuts: list[float] = []
                for w_in in in_ring:
                    lo_rx, hi_rx = ring.bounds_at_y(w_in.y)
                    near_side = (w_in.x - lo_rx <= 72.0) if side_name == "left" else (hi_rx - w_in.x <= 72.0)
                    if near_side:
                        tw = max(0.05, min(0.95, (w_in.y - MAT_TL[1]) / max(1.0, y_span_rope)))
                        cuts.append(tw)
                cuts = sorted(set(round(c, 3) for c in cuts))
                pts_t = [0.0] + cuts + [1.0]
                for si in range(len(pts_t) - 1):
                    t0, t1 = pts_t[si], pts_t[si + 1]
                    if t1 - t0 < 0.01:
                        continue
                    y_slice = MAT_TL[1] + y_span_rope * ((t0 + t1) * 0.5)
                    draw_items.append((y_slice, 0, ("side_rope", side_name, t0, t1)))

            draw_items.sort(key=lambda item: (item[0], item[1]))
            for _, _, entity in draw_items:
                if isinstance(entity, tuple) and entity[0] == "side_rope":
                    ring.draw_side_rope_slice_32(fb32, entity[1], entity[2], entity[3])
                elif isinstance(entity, LadderProp):
                    entity.draw_32(fb32, mat_oy=mat_oy)
                elif isinstance(entity, Wrestler):
                    tag_c = ((255, 214, 64) if entity.control == "P1" else ((72, 192, 255) if entity.control == "P2" else None)) if multi_man else None
                    d_sc = ring.y_depth_scale(entity.y, outside_ring=False)
                    is_locked = bool(p1.manual_target_lock and entity is p1.target)
                    entity.draw_32(
                        fb32,
                        mat_oy=mat_oy,
                        ring_tag_col=tag_c,
                        is_p1_target=(multi_man and entity is p1.target),
                        is_locked_target=is_locked,
                        depth_scale=d_sc,
                        interp_alpha=interp_alpha,
                        rim_color=rim_col,
                        occlusion_dim=occ_in.get(id(entity), 0.0),
                        effects_enabled=self.effects_enabled,
                        weapon_props_32=ring.weapon_props_32,
                    )
                    if is_ladder and ladder.state == "carried" and ladder.carrier is entity:
                        ladder.draw_32(fb32, mat_oy=mat_oy)
                else:
                    entity.draw_32(
                        fb32,
                        mat_oy=mat_oy,
                        interp_alpha=interp_alpha,
                        rim_color=rim_col,
                        effects_enabled=self.effects_enabled,
                    )
            for it_ov in match.interactions:
                if it_ov.done:
                    continue
                pts = [w for w in it_ov.participants() if not w.outside_ring]
                if len(pts) == 2:
                    back_w = pts[0] if pts[0].y <= pts[1].y else pts[1]
                    back_w.draw_arm_wrap_32(fb32, mat_oy=mat_oy, depth_scale=ring.y_depth_scale(back_w.y, outside_ring=False), interp_alpha=interp_alpha)
            match.draw_paired_32(fb32, outside_only=False, mat_oy=mat_oy)
            if is_ladder:
                belt.draw_32(fb32)

            ring.draw_front_ropes_32(fb32)
            ring.draw_cage_front_32(fb32)
            ring.draw_announce_table_32(fb32, cam_dx=cam_dx)

            outside = [w for w in wrestlers if w.outside_ring and w.role != "eliminated"]
            occ_out: dict[int, float] = {}
            for wi in outside:
                for fg in outside:
                    if fg is wi or fg.state == "paired" or wi.state == "paired":
                        continue
                    dy_o = fg.y - wi.y
                    if 2.0 < dy_o < 42.0 and abs(fg.x - wi.x) < 62.0 and abs(fg.z - wi.z) < 48.0:
                        occ_out[id(wi)] = 0.09
                        break
            for entity in sorted(outside, key=lambda e: e.y):
                tag_c = ((255, 214, 64) if entity.control == "P1" else ((72, 192, 255) if entity.control == "P2" else None)) if multi_man else None
                d_sc = ring.y_depth_scale(entity.y, outside_ring=True)
                is_locked = bool(p1.manual_target_lock and entity is p1.target)
                entity.draw_32(
                    fb32,
                    mat_oy=0.0,
                    ring_tag_col=tag_c,
                    is_p1_target=(multi_man and entity is p1.target),
                    is_locked_target=is_locked,
                    depth_scale=d_sc,
                    interp_alpha=interp_alpha,
                    rim_color=rim_col,
                    occlusion_dim=occ_out.get(id(entity), 0.0),
                    effects_enabled=self.effects_enabled,
                    weapon_props_32=ring.weapon_props_32,
                )
            for it_ov in match.interactions:
                if it_ov.done:
                    continue
                pts = [w for w in it_ov.participants() if w.outside_ring]
                if len(pts) == 2:
                    back_w = pts[0] if pts[0].y <= pts[1].y else pts[1]
                    back_w.draw_arm_wrap_32(fb32, mat_oy=0.0, depth_scale=ring.y_depth_scale(back_w.y, outside_ring=True), interp_alpha=interp_alpha)
            match.draw_paired_32(fb32, outside_only=True, mat_oy=0.0)

            if self.effects_enabled:
                for sm in self.smears:
                    draw_smear_32(sm, fb32)
                for sw in self.sweats:
                    draw_sweat_32(sw, fb32)
                for sp in self.sparks:
                    sp.draw_32(fb32)

            if self.debug_collision:
                draw_collision_debug_32(fb32, self)
            self.atmosphere.draw_lighting_32(
                fb32,
                theme=self.ring_theme,
                effects_enabled=self.effects_enabled,
                reduced_motion=self.reduced_motion,
            )
        finally:
            ring.mat_bounce = saved_mat

        if self.reduced_motion or self.clock.is_paused:
            return 0, 0
        if self.hit_stop > 0.0:
            return self.rng_hub.fx.choice((-2, 2)), self.rng_hub.fx.choice((-2, 2))
        if self.shake_timer > 0.0:
            return (
                int(self.rng_hub.fx.uniform(-self.shake_mag, self.shake_mag)),
                int(self.rng_hub.fx.uniform(-self.shake_mag, self.shake_mag)),
            )
        return 0, 0

    def state_snapshot(self) -> dict:
        """Authoritative gameplay state snapshot for deterministic Gate #2 comparison."""
        return {
            "tick": self.clock.tick,
            "match_mode": self.match_mode,
            "match_state": self.match.mode,
            "hit_stop": round(self.hit_stop, 6),
            "ref": (round(self.ref.x, 6), round(self.ref.y, 6), self.ref.state),
            "interactions": [
                (it.kind, it.phase, it.move_name, round(it.meter, 6), it.pin_count, round(it.timer, 6))
                for it in self.match.interactions
                if not it.done
            ],
            "wrestlers": [
                (
                    w.slot,
                    w.state,
                    round(w.state_time, 6),
                    round(w.x, 6),
                    round(w.y, 6),
                    round(w.z, 6),
                    round(w.vx, 6),
                    round(w.vy, 6),
                    round(w.vz, 6),
                    w.facing,
                    round(w.damage, 6),
                    round(w.stamina, 6),
                    round(w.momentum, 6),
                    w.buf_btn,
                    w.buf_ticks,
                    w.post_interaction_grace_ticks,
                )
                for w in self.wrestlers
            ],
        }


def main() -> None:
    install_crash_handler()
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FPS.ProWrestling.2K26")
        except Exception:
            pass
    pygame.init()
    pygame.joystick.init()

    from display_presenter import DisplayPresenter

    root_dir = get_resource_root()
    data_dir = get_user_data_dir()
    assets_dir = os.path.join(root_dir, "assets")
    icon_path = os.path.join(assets_dir, "fps_pro_wrestling_2k26_icon.png")
    if os.path.isfile(icon_path):
        try:
            pygame.display.set_icon(pygame.image.load(icon_path))
        except Exception:
            pass
    settings_store = SettingsStore(resolve_save_path("game_settings.json", data_dir))
    presenter = DisplayPresenter(
        display_mode=settings_store.settings.display_mode,
        integer_scale=settings_store.settings.integer_scale,
        caption="FPS Pro Wrestling 2K26 — 32-Bit Arcade",
    )
    screen = presenter.canvas
    sfx = SoundBank()
    sim = MatchSimulation(assets_dir=assets_dir, root_dir=data_dir, seed=42)
    settings_store = SettingsStore(resolve_save_path("game_settings.json", data_dir), bindings=sim.bindings)
    presenter.apply_settings(settings_store.settings)
    fb32 = pygame.Surface((FB_W, FB_H))
    frame_clock = pygame.time.Clock()
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    callout_font = pygame.font.SysFont("segoeui", 18, bold=True)

    joysticks: dict[int, pygame.joystick.Joystick] = {}

    def refresh_joysticks() -> list[pygame.joystick.Joystick]:
        return [joysticks[iid] for iid in sorted(joysticks.keys())]

    for idx in range(pygame.joystick.get_count()):
        j = pygame.joystick.Joystick(idx)
        joysticks[j.get_instance_id()] = j

    portraits = load_32bit_portraits(assets_dir)
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}

    career_state = CareerState(resolve_save_path("career_save.json", data_dir))
    career_state.load()

    def draw_audio_toast() -> None:
        msg_txt = ""
        msg_t = 0.0
        is_alert = False
        if shell._toast_timer > 0.0 and shell._toast_text:
            msg_txt, msg_t = shell._toast_text, shell._toast_timer
            is_alert = "ERROR" in msg_txt.upper() or "WARNING" in msg_txt.upper()
        elif sfx.toast_timer > 0.0 and sfx.toast_text:
            msg_txt, msg_t = sfx.toast_text, sfx.toast_timer
        if msg_t <= 0.0 or not msg_txt:
            return
        alpha = max(0, min(255, int(255 * min(1.0, msg_t / 0.35))))
        pill = build_text_plate(
            msg_txt, font, (255, 214, 200) if is_alert else (246, 246, 250),
            THEME["danger"] if is_alert else THEME["gold"], alpha=232, height=26, pad_x=12, max_w=WINDOW_W - 140,
            tag="ALERT" if is_alert else "",
        )
        pill.set_alpha(alpha)
        screen.blit(pill, (WINDOW_W - pill.get_width() - 16, WINDOW_H - pill.get_height() - 32))

    def draw_loading_banner(m_mode: str, target_n: int) -> None:
        msg = "ROYAL RUMBLE!" if m_mode == "ROYAL RUMBLE" else (f"ENTERING THE RING ({target_n} LEGENDS)..." if target_n > 2 else "ENTERING THE RING...")
        headline_plate(screen, msg, WINDOW_W // 2, WINDOW_H // 2 - 28, 32)
        presenter.present()
        pygame.event.pump()

    from app_shell import AppShell

    shell = AppShell(
        sim=sim,
        sfx=sfx,
        portraits=portraits,
        career_state=career_state,
        settings_store=settings_store,
        p2_is_human=(len(joysticks) >= 2),
        on_loading=draw_loading_banner,
        start_with_intro=True,
        display_presenter=presenter,
    )
    shell._prev_pad_count = len(joysticks)
    replay = InstantReplayController()
    prev_app_mode = shell.app_mode
    wfest_runner = None

    # Developer / smoke-test hooks (never saved): FPSPW_MATCH_VIEW="SIM 3D", FPSPW_AUTOSTART="quick" or a
    # match mode ("STEEL CAGE", "LADDER", "TAG TEAM", "ROYAL RUMBLE", "WRESTLEFEST"), FPSPW_QUIT_AFTER=<frames>.
    if os.environ.get("FPSPW_MATCH_VIEW"):
        shell.settings_store.settings.match_view = os.environ["FPSPW_MATCH_VIEW"]
    _auto = os.environ.get("FPSPW_AUTOSTART", "")
    if _auto.upper() == "WRESTLEFEST":
        shell.set_mode("wrestlefest")
    elif _auto:
        _cfg = shell.quick_match_cfg(seed=1)
        if _auto.upper() not in ("QUICK", "1"):
            _cfg["match_mode"] = _auto.upper()
            if _cfg["match_mode"] == "TAG TEAM":
                _cfg["roster_ids"] = [r["id"] for r in ROSTER[:4]]
            elif _cfg["match_mode"] == "ROYAL RUMBLE":
                _cfg["roster_ids"] = _cfg["roster_ids"][:1]
                _cfg["rumble_size"] = int(os.environ.get("FPSPW_RUMBLE_SIZE", "10"))
        shell.launch_match(_cfg, skip_entrance=True)
    _quit_after = int(os.environ.get("FPSPW_QUIT_AFTER", "0") or 0)
    _frames_run = 0

    while shell.running:
        raw_dt = frame_clock.tick(FPS) / 1000.0
        _frames_run += 1
        if _quit_after and _frames_run >= _quit_after:
            shell.running = False
        pads = refresh_joysticks()
        pad1 = pads[0] if len(pads) >= 1 else None
        pad2 = pads[1] if len(pads) >= 2 else None
        shell.check_controller_disconnect(len(pads))
        active_now, p1, p2, p2_human_active = sim.resolve_players(pad2=pad2)
        bindings = sim.bindings

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                shell.running = False
            elif event.type == pygame.VIDEORESIZE:
                presenter.handle_resize(event.w, event.h)
            elif event.type == pygame.JOYDEVICEADDED:
                j = pygame.joystick.Joystick(event.device_index)
                joysticks[j.get_instance_id()] = j
            elif event.type == pygame.JOYDEVICEREMOVED:
                joysticks.pop(event.instance_id, None)
            elif event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWMINIMIZED):
                shell.handle_focus_change(False)
            elif event.type in (pygame.WINDOWFOCUSGAINED, pygame.WINDOWRESTORED):
                shell.handle_focus_change(True)
            elif event.type == pygame.ACTIVEEVENT and (getattr(event, "state", 0) & 2):
                shell.handle_focus_change(bool(event.gain))
            else:
                if shell.app_mode == "wrestlefest" and event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if wfest_runner is not None:
                        wfest_runner.stop()
                    shell.set_mode("home")
                    continue
                if replay.active and event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN):
                    replay.skip()
                    continue
                shell.handle_event(
                    event,
                    pad1=pad1,
                    pad2=pad2,
                    active_now=active_now,
                    p1=p1,
                    p2=p2,
                    p2_human_active=p2_human_active,
                )

        if present3d.active() is not None and shell.app_mode not in ("match", "entrance"):
            present3d.release(presenter)
        if shell.app_mode != prev_app_mode:
            if shell.app_mode != "match":
                replay.reset()
            prev_app_mode = shell.app_mode

        ui_dt = min(0.05, raw_dt)
        shell.tick_ui(ui_dt, pad1=pad1, pad2=pad2)

        if shell.app_mode == "intro":
            shell.opening_ui.draw(screen, len(pads))
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "wrestlefest":
            if wfest_runner is None:
                from wfest.runner import WrestleFestRunner
                wfest_runner = WrestleFestRunner()
            wfest_runner.update_and_draw(raw_dt, screen)
            presenter.present()
            continue

        if shell.app_mode == "home":
            shell.home_ui.draw(screen, len(pads))
            if shell.modal_confirm is not None:
                shell.modal_confirm.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "options":
            shell.options_ui.draw(screen, as_overlay=False)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "controls":
            shell.controls_ui.draw(screen, as_overlay=False)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "select":
            shell.select_ui.draw(screen, len(pads))
            if shell.modal_confirm is not None:
                shell.modal_confirm.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "career":
            shell.career_ui.draw(screen)
            if shell.modal_confirm is not None:
                shell.modal_confirm.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "tournament":
            shell.tournament_ui.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "ppv_show":
            shell.ppv_ui.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "booking":
            shell.booking_ui.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "create_legend":
            shell.create_legend_ui.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "hall_of_fame":
            shell.hof_ui.draw(screen)
            draw_audio_toast()
            presenter.present()
            continue

        if shell.app_mode == "entrance" and shell.entrance_seq is not None:
            shell.entrance_seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
            if sim.clock.focus_lost:
                dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
                dim.fill((8, 10, 18, 140))
                screen.blit(dim, (0, 0))
                ht = big_font.render("WINDOW UNFOCUSED — ENTRANCE PAUSED", True, (255, 232, 92))
                screen.blit(ht, (WINDOW_W // 2 - ht.get_width() // 2, WINDOW_H // 2 - 14))
            draw_audio_toast()
            presenter.present()
            continue

        active_now, p1, p2, p2_human_active = sim.resolve_players(pad2=pad2)
        if p1 is None:
            continue

        # Read held directional & guard state (zeroed cleanly while paused/unfocused!)
        if sim.clock.is_paused or shell.pause_ui.active:
            held_p1 = (0.0, 0.0, False)
            held_p2 = (0.0, 0.0, False)
        else:
            keys = pygame.key.get_pressed()
            mx1 = (1.0 if keys[pygame.K_d] else 0.0) - (1.0 if keys[pygame.K_a] else 0.0)
            my1 = (1.0 if keys[pygame.K_s] else 0.0) - (1.0 if keys[pygame.K_w] else 0.0)
            blk1 = bindings.is_guard_held(keys, "P1")
            if not p2_human_active:
                mx1 += (1.0 if keys[pygame.K_RIGHT] else 0.0) - (1.0 if keys[pygame.K_LEFT] else 0.0)
                my1 += (1.0 if keys[pygame.K_DOWN] else 0.0) - (1.0 if keys[pygame.K_UP] else 0.0)
            if pad1 is not None:
                gx, gy, gblk = read_gamepad_axes(pad1, deadzone=bindings.deadzone)
                if abs(gx) > 0.05 or abs(gy) > 0.05:
                    mx1, my1 = gx, gy
                blk1 = blk1 or gblk
            held_p1 = (mx1, my1, blk1)

            if pad2 is not None:
                held_p2 = read_gamepad_axes(pad2, deadzone=bindings.deadzone)
            else:
                mx2 = (1.0 if keys[pygame.K_RIGHT] else 0.0) - (1.0 if keys[pygame.K_LEFT] else 0.0)
                my2 = (1.0 if keys[pygame.K_DOWN] else 0.0) - (1.0 if keys[pygame.K_UP] else 0.0)
                held_p2 = (mx2, my2, bindings.is_guard_held(keys, "P2"))

        # RC3 Optional Slow-Motion Finisher / Table-Break Instant Replay playback (zero sim advancement!)
        if replay.active:
            replay.update(ui_dt)
            if replay.active:
                replay.draw(screen)
                draw_audio_toast()
                presenter.present()
                continue

        # 3D sim style: the match is presented by the real-time renderer (present3d.py).
        p3d = present3d.ensure(presenter, sim) if (sim.sim_style == SIM3D and present3d.available()) else None
        if p3d is not None:
            held_p1, held_p2 = p3d.held(held_p1), p3d.held(held_p2)

        # Advance deterministic 60 Hz simulation ticks!
        sim.advance_render_frame(raw_dt, held_p1=held_p1, held_p2=held_p2, sfx=sfx, pad2=pad2)
        replay.update(ui_dt)

        # Record Career match result ONCE cleanly on victory & arm M4 PPV celebration -> results panel!
        shell.check_victory_presentation(p1)

        # Keep stereo crowd bed, scheduled brass bell dings & toast alive smoothly at display rate!
        sfx.update(min(0.05, raw_dt), crowd_excitement=sim.crowd_fx.excitement, duck_bgm=(sim.match.active_pin_or_sub() is not None))

        if p3d is not None:
            p3d.overlay.fill((0, 0, 0, 0))
            drawn = False
            if shell.pause_ui.active:
                shell.pause_ui.draw(p3d.overlay, match_label=sim.match_mode, arena_label=sim.ring_theme)
                drawn = True
            elif sim.match.is_victory and shell.results_ui is not None and shell.results_ui.visible:
                shell.results_ui.draw(p3d.overlay, portraits, sim, career_state=career_state,
                                      career_outcome=shell.last_career_outcome)
                drawn = True
            p3d.frame(drawn)
            continue

        # ---- UNIFIED 640x360 32-BIT ARCADE RENDER (VISUAL-ONLY INTERPOLATION) ----
        active_now, p1, p2, _ = sim.resolve_players(pad2=pad2)
        if p1 is None:
            continue
        is_tag = (sim.match_mode == "TAG TEAM")
        is_ladder = (sim.match_mode == "LADDER")
        is_rumble = (sim.match_mode == "ROYAL RUMBLE")
        multi_man = ((len(active_now) >= 3) or is_rumble) and not is_tag
        interp_a = 1.0 if sim.clock.is_paused else sim.clock.alpha

        ring = sim.ring
        match = sim.match
        ladder = sim.ladder
        belt = sim.belt
        rumble = sim.rumble
        camera = sim.camera
        wrestlers = sim.wrestlers

        ox, oy = sim.render_frame_32(fb32, interp_alpha=interp_a, pad2=pad2)
        if not sim.clock.is_paused and not shell.pause_ui.active and not match.is_victory:
            replay.capture_frame(fb32, enabled=sim.instant_replay_enabled, reduced_motion=sim.reduced_motion)
            rep_lbl = match.pop_replay_trigger()
            if rep_lbl:
                replay.arm_delayed_trigger(rep_lbl, delay_s=0.42)
            replay.tick_pending(ui_dt, enabled=sim.instant_replay_enabled, reduced_motion=sim.reduced_motion)
        camera.blit_32bit_to_screen(fb32, screen, ox, oy)

        res_vis = bool(shell.results_ui is not None and shell.results_ui.visible)
        for cl in sim.callouts:
            cl.draw(screen, callout_font, camera=camera)
        match.draw_ui(screen, font, big_font, multi_man=multi_man, camera=camera, hide_victory_sub=res_vis)
        if is_ladder and not match.is_victory:
            ladder.draw_ui(screen, font, belt)
        if is_rumble:
            rumble.draw_overlay_ui(
                screen, wrestlers, sim.match_elapsed, font, small_font, big_font,
                winner=match.winner if match.is_victory else None, camera=camera,
                suppress_winner_box=res_vis,
            )

        if ring.steel_cage and not match.is_victory:
            for w in wrestlers:
                if w.state in ("cage_climb", "cage_top"):
                    scx, scy = camera.world_to_screen(w.x, w.y - w.z)
                    cx = max(180, min(WINDOW_W - 180, int(scx)))
                    top_z = 116.0 if w.cage_wall == "back" else 138.0
                    if w.state == "cage_top":
                        by = max(126, int(scy + 24))
                        if sim.rules.win_cage_escape:
                            pct_e = int(round(max(0.0, min(1.0, w.cage_escape_prog)) * 100.0))
                            title_s = f"TOP OF THE CAGE! — UP/Y: ESCAPE ({pct_e}%)  |  A/B: DIVE!  |  X: DOWN"
                        else:
                            title_s = "TOP OF THE CAGE! — A / B: SUPERFLY DIVE!!   |   DOWN / X: CLIMB DOWN"
                        tp = text_plate(screen, title_s, font, cx, by - 12, (255, 255, 255), THEME["gold"], tag="CAGE", height=22)
                        if sim.rules.win_cage_escape and w.cage_escape_prog > 0.01:
                            bw, bh = 210, 10
                            slant_meter(screen, pygame.Rect(cx - bw // 2, tp.bottom + 7, bw, bh), min(1.0, w.cage_escape_prog), THEME["live"])
                    else:
                        by = max(92, int(scy - 128))
                        title_s = f"{w.name} CLIMBING — HOLD UP / TAP Y   |   B: DROP"
                        frac = max(0.0, min(1.0, w.z / top_z))
                        text_plate(screen, title_s, font, cx, by - 28, (255, 255, 255), (68, 148, 248), height=22)
                        slant_meter(screen, pygame.Rect(cx - 105, by, 210, 12), frac, (68, 152, 248))

        hud_wrestlers = active_now if is_rumble else wrestlers
        c_banner = str(sim.career_meta.get("banner", "")) if sim.career_meta is not None else ""
        ev_b = getattr(shell.event_ctx, "short_tag", "") if shell.event_ctx is not None else ""
        draw_hud(
            screen, hud_wrestlers, mini_heads, sim.match_elapsed, sim.match_mode,
            sim.gauntlet_streak, match.ringout_count, font, small_font,
            ring_theme=sim.ring_theme, hud_mode=sim.hud_mode, career_banner=c_banner,
            ladder=ladder if is_ladder else None, belt=belt if is_ladder else None,
            rumble=rumble if is_rumble else None, event_banner=ev_b,
            rules=sim.rules, falls_score=match.falls_score, iron_man_overtime=match.iron_man_overtime,
        )
        if sim.career_meta is not None and match.is_victory and not res_vis:
            text_plate(screen, "ENTER / START: VIEW RESULTS   |   R: REMATCH", font, WINDOW_W // 2, 92, (255, 255, 255), THEME["gold"], height=24)

        # Training Mode Live Telemetry HUD Bar
        if sim.match_mode == "TRAINING" and p2 is not None:
            from grapple_moves_v2 import classify_damage_tier_label
            gap_x = abs(p2.x - p1.x)
            gap_y = abs(p2.y - p1.y)
            d_tier = classify_damage_tier_label(p2.damage)
            telem = f"60Hz | P1:{p1.state} | DUMMY({sim.training_dummy_mode}):{p2.state} [{d_tier} {p2.damage:.0f}%] | GAP dx={gap_x:.0f} dy={gap_y:.0f} | 1-4:Tier 5:Pin"
            tt = small_font.render(telem, True, (132, 238, 192))
            tp = pygame.Rect(WINDOW_W // 2 - tt.get_width() // 2 - 16, 40, tt.get_width() + 32, 20)
            draw_slant(screen, tp, (8, 8, 12), 8, alpha=210)
            draw_slant(screen, pygame.Rect(tp.x, tp.y, 14, tp.h), THEME["live"], 8)
            screen.blit(tt, (tp.x + 20, tp.y + 3))

        # Phase 2 Live Collision Debug Legend Pill (when F1 overlay is active)
        if sim.debug_collision:
            p_now, p_lo, p_hi = p1._strike_anim_progress()
            act_tag = f"ACTIVE ({p_now:.2f} in [{p_lo:.2f},{p_hi:.2f}])" if (p_lo <= p_now <= p_hi) else f"{p1.state.upper()}"
            dbg_s = f"F1 COLLISION OVERLAY  |  YEL:Push  GRN:Hurt  RED:Hitbox  MAG:Grab  PUR:Shell  |  P1: {act_tag}  TGT: {p1.target.name if p1.target else 'NONE'}"
            dt_surf = small_font.render(dbg_s, True, (255, 232, 112))
            dy_box = 64 if sim.match_mode == "TRAINING" else 40
            dp = pygame.Rect(WINDOW_W // 2 - dt_surf.get_width() // 2 - 16, dy_box, dt_surf.get_width() + 32, 20)
            draw_slant(screen, dp, (8, 8, 12), 8, alpha=210)
            draw_slant(screen, pygame.Rect(dp.x, dp.y, 14, dp.h), THEME["accent"], 8)
            screen.blit(dt_surf, (dp.x + 20, dp.y + 3))

        near_any_down = (not is_ladder and not is_rumble) and any(p1.near_downed(e) for e in active_enemies(p1, wrestlers))
        if not sim.show_hints:
            pass
        elif sim.match_mode == "TRAINING" and not match.is_busy(p1):
            tip = ("TRAINING — F1:Boxes | F2:Dummy | F3:Reset | F4:100% Mom | 1-4:Dummy Tier (0/45/75/90%) | 5:Pin Drill | P:Pause", (132, 238, 192), font)
            _blit_hint(screen, *tip, WINDOW_H - 24)
        elif not match.is_busy(p1) and p1.state in ("down", "down_roll"):
            tip = ("DOWNED — TAP A / B / X / Y TO RECOVER FASTER!   UP/DOWN: ROLL DODGE", (255, 224, 112), font)
            _blit_hint(screen, *tip, WINDOW_H - 26)
        elif not match.is_busy(p1) and p1.ring_zone in ("apron_l", "apron_r"):
            tip = ("RING APRON — A / B: SPRINGBOARD DIVE!!   |   E + INWARD: ENTER RING   |   E + OUTWARD: RINGSIDE", (132, 218, 255), font)
            _blit_hint(screen, *tip, WINDOW_H - 26)
        elif not match.is_busy(p1) and near_any_down:
            can_pin_here = (not p1.outside_ring) and (match.active_pin_or_sub() is None)
            pin_seg = "   X: PIN" if can_pin_here else ""
            tip = (f"DOWN OPPONENT — A: PICK UP   B: STOMP   Y: ELBOW DROP   DIR+B: KNEE DROP{pin_seg}   DN+X: CHOKE", (255, 236, 120), font)
            _blit_hint(screen, *tip, WINDOW_H - 26)
        elif is_ladder and not match.is_busy(p1):
            if ladder.state == "carried" and ladder.carrier is p1:
                lt = "CARRYING LADDER — A: LADDER BASH!!  |  Y / E: SET UP UPRIGHT (AUTO-CENTERS UNDER BELT!)  |  B: DROP"
            elif ladder.state == "standing":
                lt = "LADDER MATCH — Y at Base: CLIMB FOR GOLD!  |  X at Base: TIP LADDER OVER!  |  Top: A/X Unhook • B Ladder Dive!"
            else:
                lt = "LADDER MATCH — X / E near Ladder: PICK UP  |  Y / E: SET UP UNDER BELT  |  Y: CLIMB & UNHOOK GOLD TO WIN!"
            tip = (lt, (255, 226, 92), font)
            _blit_hint(screen, *tip, WINDOW_H - 24)
        elif is_rumble and not match.is_busy(p1):
            tip = (f"ROYAL RUMBLE ({sim.rumble.size} LEGENDS • MAX 6 IN RING):  X near Ropes: OVER-THE-TOP ELIMINATION!  |  Heavy Running Hit/Finisher near Ropes: BLAST OUT!  |  Tab/V: Switch Target", (255, 198, 96), font)
            _blit_hint(screen, *tip, WINDOW_H - 24)
        elif is_tag and not match.is_busy(p1):
            p1_prt = get_partner(p1, wrestlers)
            if p1.is_legal and near_own_tag_corner(p1) and p1_prt is not None and p1_prt.role == "apron":
                tip = ("YOUR CORNER! — LB / E: TAG IN PARTNER (HOT TAG AT >70% DMG!)   |   X / A vs CORNERED FOE: DOUBLE TEAM!", (255, 232, 92), font)
            else:
                tip = ("TAG TEAM (2v2): Top-Left Corner + LB/E to Tag  |  Cornered Enemy + X/A: Double Team!  |  A/B/X/Y: Combat  |  RB/F: Finisher", (136, 236, 168), font)
            _blit_hint(screen, *tip, WINDOW_H - 24)
        elif ring.steel_cage and not match.is_busy(p1):
            tip = ("STEEL CAGE (PIN / SUB ONLY — NO ESCAPE):  Y at Blue Wall: Climb  |  A/B at Top: Superfly Dive!  |  X/A: Yank Climber  |  Downed: X Pin", (132, 198, 255), font)
            _blit_hint(screen, *tip, WINDOW_H - 24)
        elif not match.is_busy(p1):
            extra = "  F11:HUD" if multi_man else ""
            tip = (f"A:Punch  B:Kick  X:Grapple  Y/A+B:Run  Shift/LT:Guard/Knee/Break  F:Finisher  F10:Cam{extra}  H:Hide", (192, 204, 214), small_font)
            _blit_hint(screen, *tip, WINDOW_H - 20, left=True)

        # RC5 Per-Arena Crowd Chant Banner & 2-Man Play-by-Play Commentary Ticker
        if not shell.pause_ui.active and not res_vis:
            sim.atmosphere.draw_chant_overlay(screen, reduced_motion=sim.reduced_motion)
            sim.commentary.draw(screen, y_bottom=WINDOW_H - 30)

        # Explicit Pause Menu / Focus-Loss Overlay
        if shell.pause_ui.active:
            shell.pause_ui.draw(screen, match_label=sim.match_mode, arena_label=sim.ring_theme)
        elif sim.clock.focus_lost:
            dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            dim.fill((8, 10, 18, 140))
            screen.blit(dim, (0, 0))
            box = pygame.Rect(WINDOW_W // 2 - 240, WINDOW_H // 2 - 52, 480, 104)
            modal_box(screen, box)
            ht = display_font(30).render("PAUSED  —  WINDOW UNFOCUSED", True, (255, 255, 255))
            st = font.render("CLICK WINDOW TO RESUME", True, (200, 202, 214))
            screen.blit(ht, (box.centerx - ht.get_width() // 2, box.y + 18))
            screen.blit(st, (box.centerx - st.get_width() // 2, box.y + 60))
        elif match.is_victory and shell.results_ui is not None and shell.results_ui.visible:
            shell.results_ui.draw(screen, portraits, sim, career_state=career_state, career_outcome=shell.last_career_outcome)

        draw_audio_toast()
        presenter.present()

    pygame.quit()


if __name__ == "__main__":
    main()
