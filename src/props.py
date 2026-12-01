"""Phase 5: Interactive Ladder Match Props — Swaying Golden Championship Belt & 32-Bit Metallic Stepladder!

States for LadderProp:
  - "floor_flat" : Lying flat on the canvas (press X / E near it to pick up!)
  - "carried"    : Held by a wrestler (A = Crushing Ladder Bash! | Y / E = Set Up Upright, snaps under Belt!)
  - "standing"   : Planted upright (Y at base = Climb rung-by-rung | X at base = Tip Ladder Over!)
  - "tipping"    : Crashing sideways after being tipped or Irish-whipped into, launching climbers in 5° arcs!
"""

from __future__ import annotations

import math
import pygame

WINDOW_W, WINDOW_H = 1280, 720
BELT_WORLD_X = 640.0
BELT_WORLD_Y = 358.0


class ChampionshipBelt:
    """Swaying Golden Heavyweight Championship Belt suspended dead-center above the ring."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.x = BELT_WORLD_X
        self.y = BELT_WORLD_Y
        self.sway = 0.0
        self.sway_vel = 0.0
        self.idle_t = 0.0
        self.unhook_prog = 0.0
        self.belt_floor = 0.0  # Retains 40% looseness after a climber gets knocked off!
        self.taken = False

    def pulse_sway(self, impulse: float) -> None:
        self.sway_vel += impulse

    def on_climber_fall(self) -> None:
        # Preserve 40% of progress (capped at 45%) so tension steadily escalates!
        self.belt_floor = min(0.45, max(self.belt_floor, self.unhook_prog * 0.40))
        self.unhook_prog = self.belt_floor
        self.pulse_sway(4.2)

    def update(self, dt: float) -> None:
        self.idle_t += dt
        # Pendulum spring
        a = -22.0 * self.sway - 3.2 * self.sway_vel
        self.sway_vel += a * dt
        self.sway += self.sway_vel * dt

    def draw_32(self, surf: pygame.Surface) -> None:
        """Render suspended chain + gleaming 32-bit golden Championship Belt onto 640x360 framebuffer."""
        if self.taken:
            return
        cx = int(self.x * 0.5)
        ang = self.sway + math.sin(self.idle_t * 1.9) * 0.045
        chain_len = 46
        bx = int(cx + math.sin(ang) * chain_len)
        by = int(4 + math.cos(ang) * chain_len)

        # Metallic chain cable down from arena rafters
        pygame.draw.line(surf, (16, 18, 24), (cx, 0), (bx, by), 4)
        pygame.draw.line(surf, (186, 198, 214), (cx, 0), (bx, by), 2)
        for k in range(4, chain_len, 7):
            lx = int(cx + math.sin(ang) * k)
            ly = int(6 + math.cos(ang) * k)
            pygame.draw.circle(surf, (232, 240, 250), (lx, ly), 1)

        # Carabiner hook + gleaming Gold Championship Belt!
        pygame.draw.circle(surf, (240, 206, 62), (bx, by + 2), 4, 1)
        # Black leather strap loop
        strap = pygame.Rect(bx - 16, by + 4, 32, 11)
        pygame.draw.rect(surf, (10, 12, 16), strap.inflate(2, 2), border_radius=4)
        pygame.draw.rect(surf, (28, 26, 30), strap, border_radius=3)
        # Side gold plates
        pygame.draw.rect(surf, (218, 172, 34), (bx - 14, by + 6, 7, 7), border_radius=1)
        pygame.draw.rect(surf, (218, 172, 34), (bx + 7, by + 6, 7, 7), border_radius=1)
        # Winged-Eagle style big golden center plate
        pygame.draw.ellipse(surf, (14, 12, 8), (bx - 8, by + 2, 16, 15))
        pygame.draw.ellipse(surf, (244, 202, 48), (bx - 7, by + 3, 14, 13))
        pygame.draw.ellipse(surf, (255, 242, 156), (bx - 4, by + 5, 8, 5))
        # Crimson & diamond jewels + subtle sparkle twinkle
        pygame.draw.circle(surf, (216, 38, 46), (bx, by + 10), 2)
        if int(self.idle_t * 5.0) % 3 == 0:
            pygame.draw.line(surf, (255, 255, 240), (bx - 9, by + 5), (bx - 5, by + 5), 1)
            pygame.draw.line(surf, (255, 255, 240), (bx - 7, by + 3), (bx - 7, by + 7), 1)


class LadderProp:
    """Interactive 32-Bit Metallic Stepladder supporting Carry, Bash, Upright Setup, Dual-Climb & Tip-Over!"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.x = 560.0
        self.y = 335.0
        self.state = "floor_flat"  # "floor_flat", "carried", "standing", "tipping"
        self.carrier = None
        self.climber_left = None
        self.climber_right = None
        self.tip_angle = 0.0
        self.tip_dir = 1.0
        self.tip_timer = 0.0
        self.bash_cooldown = 0.0

    def near_base(self, x: float, y: float, radius: float = 112.0) -> bool:
        return math.hypot(x - self.x, y - self.y) <= radius

    def under_belt(self) -> bool:
        return self.state == "standing" and math.hypot(self.x - BELT_WORLD_X, self.y - BELT_WORLD_Y) <= 95.0

    def has_climbers(self) -> bool:
        return (self.climber_left is not None) or (self.climber_right is not None)

    def other_climber(self, w):
        if w is self.climber_left:
            return self.climber_right
        if w is self.climber_right:
            return self.climber_left
        return None

    def release_climber(self, w) -> None:
        if self.climber_left is w:
            self.climber_left = None
        if self.climber_right is w:
            self.climber_right = None

    def pick_up(self, w, sfx) -> bool:
        if self.state != "floor_flat" or w.outside_ring or not w.can_act():
            return False
        if not self.near_base(w.x, w.y, radius=118.0):
            return False
        self.state = "carried"
        self.carrier = w
        self.x, self.y = w.x, w.y
        sfx.play("ladder_pickup", x=self.x)
        return True

    def drop(self, w=None) -> None:
        if self.state != "carried":
            return
        if w is not None and self.carrier is not w:
            return
        if self.carrier is not None:
            self.x, self.y = self.carrier.x, self.carrier.y
        self.carrier = None
        self.state = "floor_flat"

    def setup_upright(self, w, ring, sfx) -> bool:
        if self.state != "carried" or self.carrier is not w:
            return False
        # Auto-align cleanly beneath the golden championship belt when near center of ring!
        if math.hypot(w.x - BELT_WORLD_X, w.y - BELT_WORLD_Y) <= 170.0:
            self.x, self.y = BELT_WORLD_X, BELT_WORLD_Y
        else:
            min_x, max_x = ring.bounds_at_y(w.y)
            self.x = max(min_x + 48.0, min(max_x - 48.0, w.x))
            self.y = max(ring.min_y + 24.0, min(ring.max_y - 24.0, w.y))
        self.carrier = None
        self.state = "standing"
        self.tip_angle = 0.0
        sfx.play("ladder_setup", x=self.x)
        ring.trigger_mat_bounce(45.0)
        return True

    def start_climb(self, w, sfx) -> bool:
        if self.state != "standing" or w.outside_ring or not w.can_act():
            return False
        if not self.near_base(w.x, w.y, radius=118.0):
            return False
        # Pick whichever side of the A-frame is free (prefer wrestler's side!)
        prefer_left = w.x <= self.x
        if prefer_left and self.climber_left is None:
            slot = "left"
        elif (not prefer_left) and self.climber_right is None:
            slot = "right"
        elif self.climber_left is None:
            slot = "left"
        elif self.climber_right is None:
            slot = "right"
        else:
            return False

        if slot == "left":
            self.climber_left = w
            w.x = self.x - 44.0
            w.facing = "R"
        else:
            self.climber_right = w
            w.x = self.x + 44.0
            w.facing = "L"
        w.y = self.y + 4.0
        w.z = 20.0
        w.vx = w.vy = w.vz = 0.0
        w.start_state("ladder_climb")
        w.ladder_side = slot
        sfx.play("ladder_climb", x=self.x)
        return True

    def tip_over(self, push_dir: float, ring, sfx, belt: ChampionshipBelt) -> list:
        """Tip a standing ladder sideways, launching any climbers in huge 5-degree tumbling arcs!"""
        if self.state != "standing":
            return []
        self.state = "tipping"
        self.tip_dir = 1.0 if push_dir >= 0 else -1.0
        self.tip_angle = 0.0
        self.tip_timer = 0.0
        launched = []
        for cl in (self.climber_left, self.climber_right):
            if cl is not None:
                launched.append(cl)
                cl.start_state("fall")
                cl.damage = min(100.0, cl.damage + cl.sim_dmg_scale * (10.5))
                cl.vx = self.tip_dir * 310.0 + (-75.0 if cl is self.climber_left else 75.0)
                cl.vy = 55.0
                cl.vz = 265.0
        self.climber_left = None
        self.climber_right = None
        if launched:
            belt.on_climber_fall()
            sfx.play("crowd_ooh")
        sfx.play("ladder_bash", x=self.x, volume=0.88)
        ring.trigger_mat_bounce(80.0)
        return launched

    def update(self, dt: float, ring, sfx) -> None:
        if self.bash_cooldown > 0.0:
            self.bash_cooldown = max(0.0, self.bash_cooldown - dt)
        if self.state == "carried":
            if self.carrier is None or self.carrier.role != "active" or self.carrier.state in ("hit", "fall", "down", "grapple", "paired", "throw_vic"):
                self.drop()
            else:
                self.x = self.carrier.x
                self.y = self.carrier.y
        elif self.state == "standing":
            # Verify climbers are still actually in ladder states
            for attr in ("climber_left", "climber_right"):
                cl = getattr(self, attr)
                if cl is not None and cl.state not in ("ladder_climb", "ladder_top"):
                    setattr(self, attr, None)
        elif self.state == "tipping":
            self.tip_timer += dt
            self.tip_angle = min(88.0, (self.tip_timer / 0.38) * 88.0) * self.tip_dir
            if self.tip_timer >= 0.42:
                if getattr(ring, "sim_style", "") == "sim3d":
                    lo_x, hi_x = ring.bounds_at_y(self.y)
                    self.x = max(lo_x, min(hi_x, self.x + self.tip_dir * 68.0))
                else:
                    self.x = max(250.0, min(1030.0, self.x + self.tip_dir * 68.0))
                self.state = "floor_flat"
                self.tip_angle = 0.0
                sfx.play("ladder_crash", x=self.x)
                ring.trigger_mat_bounce(55.0)

    def _draw_stepladder_32(self, surf: pygame.Surface, cx: int, cy: int, angle_deg: float = 0.0) -> None:
        """Render crisp 32-bit metallic aluminum A-frame stepladder onto 640x360 framebuffer."""
        w, h = 60, 114
        tmp = pygame.Surface((w, h), pygame.SRCALPHA)
        # Left & right angled aluminum rails
        top_l, top_r = (w // 2 - 9, 6), (w // 2 + 9, 6)
        bot_l, bot_r = (8, h - 4), (w - 8, h - 4)
        # Top cap plate
        pygame.draw.rect(tmp, (14, 16, 22), (w // 2 - 12, 3, 24, 7), border_radius=2)
        pygame.draw.rect(tmp, (186, 198, 214), (w // 2 - 11, 4, 22, 5), border_radius=1)
        pygame.draw.line(tmp, (242, 248, 255), (w // 2 - 10, 5), (w // 2 + 10, 5), 1)
        # 7 sturdy metallic rungs
        for i in range(1, 8):
            t = i / 8.0
            lx = int(top_l[0] + (bot_l[0] - top_l[0]) * t)
            rx = int(top_r[0] + (bot_r[0] - top_r[0]) * t)
            ry = int(top_l[1] + (bot_l[1] - top_l[1]) * t)
            pygame.draw.line(tmp, (14, 16, 22), (lx, ry), (rx, ry), 4)
            pygame.draw.line(tmp, (164, 178, 196), (lx, ry), (rx, ry), 2)
            pygame.draw.line(tmp, (236, 244, 252), (lx + 1, ry - 1), (rx - 1, ry - 1), 1)
        # Thick outer metallic rails with dark 1px outline & highlight
        for p0, p1 in ((top_l, bot_l), (top_r, bot_r)):
            pygame.draw.line(tmp, (14, 16, 22), p0, p1, 6)
            pygame.draw.line(tmp, (148, 162, 182), p0, p1, 4)
            pygame.draw.line(tmp, (234, 242, 252), (p0[0] - 1, p0[1]), (p1[0] - 1, p1[1]), 1)
        # Black rubber foot pads
        pygame.draw.rect(tmp, (18, 20, 26), (bot_l[0] - 3, bot_l[1] - 2, 6, 4))
        pygame.draw.rect(tmp, (18, 20, 26), (bot_r[0] - 3, bot_r[1] - 2, 6, 4))

        if abs(angle_deg) > 0.5:
            rot = pygame.transform.rotate(tmp, -angle_deg)
            surf.blit(rot, (cx - rot.get_width() // 2, cy - rot.get_height() + 6))
        else:
            surf.blit(tmp, (cx - w // 2, cy - h + 4))

    def draw_32(self, surf: pygame.Surface, mat_oy: float = 0.0) -> None:
        sx = int(self.x * 0.5)
        sy = int((self.y + mat_oy) * 0.5)

        if self.state == "floor_flat":
            # Horizontal metallic ladder resting flat on the mat
            lx0, lx1 = sx - 44, sx + 44
            pygame.draw.ellipse(surf, (14, 16, 22, 90), (lx0 - 2, sy - 4, 92, 12))
            for y_off in (-5, +4):
                pygame.draw.line(surf, (14, 16, 22), (lx0, sy + y_off), (lx1, sy + y_off), 4)
                pygame.draw.line(surf, (176, 188, 204), (lx0, sy + y_off), (lx1, sy + y_off), 2)
                pygame.draw.line(surf, (238, 246, 255), (lx0, sy + y_off - 1), (lx1, sy + y_off - 1), 1)
            for rx in range(lx0 + 8, lx1 - 4, 12):
                pygame.draw.line(surf, (14, 16, 22), (rx, sy - 5), (rx, sy + 4), 3)
                pygame.draw.line(surf, (206, 216, 230), (rx, sy - 4), (rx, sy + 3), 1)

        elif self.state == "carried" and self.carrier is not None:
            f = 1 if self.carrier.facing == "R" else -1
            swing_y = -6 if (self.carrier.state == "punch" and self.carrier.state_time < 0.14) else 0
            cx = sx + f * (26 if self.carrier.state == "punch" else 12)
            cy = sy - 38 + swing_y
            lx0, lx1 = cx - 40, cx + 40
            for y_off in (-4, +4):
                pygame.draw.line(surf, (14, 16, 22), (lx0, cy + y_off), (lx1, cy + y_off), 4)
                pygame.draw.line(surf, (182, 194, 212), (lx0, cy + y_off), (lx1, cy + y_off), 2)
                pygame.draw.line(surf, (242, 248, 255), (lx0, cy + y_off - 1), (lx1, cy + y_off - 1), 1)
            for rx in range(lx0 + 8, lx1 - 4, 12):
                pygame.draw.line(surf, (14, 16, 22), (rx, cy - 4), (rx, cy + 4), 3)
                pygame.draw.line(surf, (214, 224, 238), (rx, cy - 3), (rx, cy + 3), 1)

        elif self.state in ("standing", "tipping"):
            # Soft shadow at ladder base
            sh = pygame.Surface((56, 14), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (14, 16, 22, 110), (0, 0, 56, 14))
            surf.blit(sh, (sx - 28, sy - 7))
            self._draw_stepladder_32(surf, sx, sy, angle_deg=self.tip_angle)

    def draw_ui(self, screen: pygame.Surface, font: pygame.font.Font, belt: ChampionshipBelt) -> None:
        """Draw floating Unhook Belt Meter & Climb prompts (angled broadcast plates) on the 1280x720 screen."""
        if belt.taken:
            return
        from ui_kit import THEME, draw_slant, font as ui_font
        top_climbers = [c for c in (self.climber_left, self.climber_right) if c is not None and c.state == "ladder_top"]
        gold = (255, 204, 46)

        def _plate(text: str, y: int) -> None:
            lbl = ui_font(13).render(text, True, THEME["text"])
            tp = pygame.Rect(WINDOW_W // 2 - lbl.get_width() // 2 - 26, y, lbl.get_width() + 52, 22)
            draw_slant(screen, tp, (8, 8, 12), 8, alpha=226)
            draw_slant(screen, pygame.Rect(tp.x, tp.y, 14, tp.h), gold, 8)
            screen.blit(lbl, (tp.x + 30, tp.centery - lbl.get_height() // 2))

        if top_climbers and self.under_belt():
            bw, bh = 250, 14
            bx, by = WINDOW_W // 2 - bw // 2, 424
            dual = len([c for c in (self.climber_left, self.climber_right) if c is not None]) >= 2
            lbl_s = "LADDER BRAWL!  A: PUNCH RIVAL  |  X: UNHOOK BELT!" if dual else "REACH FOR THE GOLD!  HOLD / MASH A OR X  |  B: LADDER DIVE!"
            _plate(lbl_s, by - 28)
            back = pygame.Rect(bx - 4, by - 3, bw + 8, bh + 6)
            draw_slant(screen, back, (8, 8, 12), 7, alpha=230)
            draw_slant(screen, pygame.Rect(bx, by, bw, bh), (34, 34, 42), 6)
            fill = int(bw * max(0.0, min(1.0, belt.unhook_prog)))
            if fill > 6:
                draw_slant(screen, pygame.Rect(bx, by, fill, bh), gold, 6)
            # Show retained 40% looseness floor tick!
            if belt.belt_floor > 0.02:
                fx = bx + int(bw * belt.belt_floor)
                pygame.draw.line(screen, THEME["accent"], (fx, by - 3), (fx, by + bh + 2), 2)
        elif top_climbers:
            _plate("TOP OF THE LADDER!  B: SUPERFLY LADDER DIVE!!   |   DOWN: CLIMB DOWN", 110)
