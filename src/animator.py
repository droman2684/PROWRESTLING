"""AAA 2D Arcade Animation FX: motion trails, strike smears, sweat droplets, canvas dust puffs, callouts, crowd flashes, and dynamic camera."""
import math
import random
import pygame


class MotionTrail:
    """Translucent tinted afterimage ghost for silky-smooth 60 FPS high-speed strikes, dives & rope runs."""

    def __init__(self, surf: pygame.Surface, x: int, y: int, tint: tuple[int, int, int], alpha: int = 120) -> None:
        self.surf = surf.copy()
        self.surf.fill((tint[0] // 3, tint[1] // 3, tint[2] // 3, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.x = x
        self.y = y
        self.alpha = float(alpha)

    def update(self, dt: float) -> bool:
        self.alpha -= 720.0 * dt
        return self.alpha > 8.0

    def draw(self, target: pygame.Surface) -> None:
        self.surf.set_alpha(int(max(0, min(255, self.alpha))))
        target.blit(self.surf, (self.x, self.y))


class StrikeSmear:
    """Crisp Capcom/Fire Pro curved motion-smear swoosh on punches, chops, kicks & superkicks."""

    def __init__(self, x: float, y: float, facing: str, color: tuple[int, int, int], kind: str = "punch") -> None:
        self.x = x
        self.y = y
        self.facing = facing
        self.color = color
        self.kind = kind
        self.timer = 0.14 if kind == "kick" else 0.11
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface) -> None:
        p = 1.0 - (self.timer / self.max_timer)
        alpha = max(0, int(220 * (1.0 - p)))
        f = 1 if self.facing == "R" else -1
        w, h = 112, 74
        tmp = pygame.Surface((w, h), pygame.SRCALPHA)
        if self.kind == "kick":
            rect = pygame.Rect(6, 6, w - 12, h - 12)
            start_a = -0.3 if f > 0 else math.pi - 1.2
            end_a = 1.2 if f > 0 else math.pi + 0.3
            pygame.draw.arc(tmp, (*self.color, alpha), rect, start_a, end_a, 8)
            pygame.draw.arc(tmp, (255, 255, 248, alpha), rect.inflate(-8, -8), start_a, end_a, 4)
        else:
            y_mid = h // 2
            x0 = 12 if f > 0 else w - 12
            x1 = int(x0 + f * (76 * (0.45 + 0.55 * p)))
            pygame.draw.line(tmp, (*self.color, alpha), (x0, y_mid), (x1, y_mid), 9)
            pygame.draw.line(tmp, (255, 255, 248, alpha), (x0, y_mid), (x1, y_mid), 4)
        surf.blit(tmp, (int(self.x - w // 2), int(self.y - h // 2)))


class SweatDrop:
    """Flying arcade sweat spray droplet on hard punches, chops, kicks & chair shots!"""

    def __init__(self, x: float, y: float, dir_x: float) -> None:
        self.x = x
        self.y = y
        self.vx = dir_x * random.uniform(140.0, 320.0) + random.uniform(-45.0, 45.0)
        self.vy = random.uniform(-240.0, -75.0)
        self.timer = random.uniform(0.24, 0.42)
        self.max_timer = self.timer
        self.r = random.choice((2, 3))

    def update(self, dt: float) -> bool:
        self.vy += 880.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface) -> None:
        alpha = max(0, int(235 * (self.timer / self.max_timer)))
        tmp = pygame.Surface((self.r * 2 + 2, self.r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (226, 244, 255, alpha), (self.r + 1, self.r + 1), self.r)
        surf.blit(tmp, (int(self.x - self.r), int(self.y - self.r)))


class DustPuff:
    """Expanding mat canvas dust puff when a wrestler slams, stomps, or crashes onto the ring!"""

    def __init__(self, x: float, y: float, vx: float, vy: float, size: float = 12.0) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.size = size
        self.timer = random.uniform(0.26, 0.44)
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.90
        self.vy *= 0.90
        self.size += 26.0 * dt
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface) -> None:
        t = self.timer / self.max_timer
        alpha = max(0, int(135 * t))
        r = max(2, int(self.size))
        tmp = pygame.Surface((r * 2 + 2, r + 4), pygame.SRCALPHA)
        pygame.draw.ellipse(tmp, (238, 232, 218, alpha), (1, 1, r * 2, r))
        surf.blit(tmp, (int(self.x - r), int(self.y - r // 2)))


class FloatingCallout:
    """Snappy floating arcade combat callout ('CHOP!', 'BIG BOOT!', 'GUARD!', 'NEAR FALL!!')."""

    def __init__(self, text: str, x: float, y: float, color: tuple[int, int, int] = (255, 238, 96)) -> None:
        self.text = text
        self.x = x
        self.y = y
        self.color = color
        self.timer = 0.72
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.y -= 52.0 * dt
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface, font: pygame.font.Font, camera=None) -> None:
        alpha = max(0, min(255, int(255 * min(1.0, self.timer / 0.25))))
        sh = font.render(self.text, True, (14, 16, 20))
        fg = font.render(self.text, True, self.color)
        sh.set_alpha(alpha)
        fg.set_alpha(alpha)
        sx, sy = camera.world_to_screen(self.x, self.y) if camera is not None else (self.x, self.y)
        px = int(sx - fg.get_width() // 2)
        py = int(sy)
        surf.blit(sh, (px + 2, py + 2))
        surf.blit(fg, (px, py))


class CrowdFlash:
    """Sparkling 1990s PPV camera flash bulb in the arena stands."""

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y
        self.timer = random.uniform(0.10, 0.20)
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface) -> None:
        p = 1.0 - (self.timer / self.max_timer)
        r = int(16 * math.sin(p * math.pi)) + 2
        alpha = int(240 * math.sin(p * math.pi))
        tmp = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        c = r + 2
        pygame.draw.circle(tmp, (255, 252, 236, alpha // 2), (c, c), r)
        pygame.draw.line(tmp, (255, 255, 255, alpha), (c - r, c), (c + r, c), 2)
        pygame.draw.line(tmp, (255, 255, 255, alpha), (c, c - r), (c, c + r), 2)
        surf.blit(tmp, (self.x - c, self.y - c))


class ArenaCrowdFX:
    """Manages animated 3-frame arcade crowd reactions, reactive ringside commentators & PPV camera flashes."""

    def __init__(self) -> None:
        self.flashes: list[CrowdFlash] = []
        self.excitement = 0.0
        self.phase = 0.0
        self.flash_cd = 0.25
        self.reduced_motion: bool = False
        self.commentator_state: str = "call"  # "call", "point", "shock", "cheer"
        self.commentator_timer: float = 0.0

    def trigger_commentator(self, state: str, duration: float = 1.25) -> None:
        """Set live ringside commentator reaction ('call', 'point', 'shock', 'cheer')."""
        prio = {"call": 0, "point": 1, "shock": 2, "cheer": 3}
        if prio.get(state, 0) >= prio.get(self.commentator_state, 0) or self.commentator_timer <= 0.05:
            self.commentator_state = state
            self.commentator_timer = max(self.commentator_timer, duration)

    def trigger_pop(self, strength: float = 1.0) -> None:
        self.excitement = min(1.0, self.excitement + strength)
        if strength >= 0.72:
            self.trigger_commentator("shock", 1.35)
        elif strength >= 0.35:
            self.trigger_commentator("point", 0.85)
        if self.reduced_motion:
            return
        count = 6 if strength >= 0.8 else 2
        for _ in range(count):
            self.flashes.append(CrowdFlash(random.randint(40, 1240), random.randint(24, 175)))

    def update(self, dt: float, reduced_motion: bool | None = None) -> None:
        if reduced_motion is not None:
            self.reduced_motion = bool(reduced_motion)
        self.excitement = max(0.0, self.excitement - 0.55 * dt)
        if self.commentator_timer > 0.0:
            self.commentator_timer = max(0.0, self.commentator_timer - dt)
            if self.commentator_timer <= 0.0:
                self.commentator_state = "call"
        if self.reduced_motion:
            self.flashes.clear()
            return
        self.phase += dt * (4.5 + 8.0 * self.excitement)
        self.flash_cd -= dt
        if self.flash_cd <= 0.0:
            self.flash_cd = random.uniform(0.14, 0.55) * (1.0 - 0.65 * self.excitement)
            self.flashes.append(CrowdFlash(random.randint(30, 1250), random.randint(24, 180)))
        self.flashes = [f for f in self.flashes if f.update(dt)]

    @property
    def crowd_anim_frame(self) -> int:
        """0 = watching/seated, 1 = excited bounce/clap, 2 = arms-up wild pop (frozen to 0 under reduced_motion)."""
        if self.reduced_motion:
            return 0
        if self.excitement >= 0.58:
            return 2 if (int(self.phase * 1.4) % 2 == 0) else 1
        if self.excitement >= 0.18:
            return 1 if (int(self.phase * 1.0) % 2 == 0) else 0
        return 1 if (int(self.phase * 0.45) % 4 == 0) else 0

    @property
    def crowd_bob_y(self) -> int:
        if self.reduced_motion or self.excitement < 0.05:
            return 0
        return int(-abs(math.sin(self.phase)) * 6.0 * self.excitement)

    def draw_flashes(self, surf: pygame.Surface) -> None:
        if self.reduced_motion:
            return
        for f in self.flashes:
            f.draw(surf)


class DynamicCamera:
    """WWF Royal Rumble-inspired Dead-Zone Tiered Arcade Camera: rock-solid ring footing during brawls,
    smooth tiered panning outside dead-zone, and deliberate dramatic zoom ONLY on slams/pins/finishers!"""

    def __init__(self, width: int = 1280, height: int = 720) -> None:
        self.w = width
        self.h = height
        self.cx = width * 0.5
        self.cy = height * 0.5
        self.zoom = 1.0

    def update(self, dt: float, focus_x: float, focus_y: float, target_zoom: float, reduced_motion: bool = False) -> None:
        if reduced_motion:
            self.cx = self.w * 0.5
            self.cy = self.h * 0.5
            self.zoom = 1.0
            return
        # Responsive WrestleFest-inspired arcade tracking: tight dead-zone + smooth tiered pan!
        dx = focus_x - self.cx
        dy = focus_y - self.cy
        dz_x, dz_y = 44.0, 20.0
        if abs(dx) > dz_x:
            ex = dx - math.copysign(dz_x, dx)
            spd_x = 240.0 if abs(ex) < 60.0 else (440.0 if abs(ex) < 140.0 else 680.0)
            step_x = math.copysign(min(abs(ex), spd_x * dt), ex)
            self.cx += step_x
        if abs(dy) > dz_y:
            ey = dy - math.copysign(dz_y, dy)
            spd_y = 160.0 if abs(ey) < 40.0 else 320.0
            step_y = math.copysign(min(abs(ey), spd_y * dt), ey)
            self.cy += step_y
        z_lerp = min(1.0, dt * 6.5)
        self.zoom += (target_zoom - self.zoom) * z_lerp
        if abs(self.zoom - 1.0) < 0.002 and target_zoom <= 1.001:
            self.zoom = 1.0

    def blit_to_screen(self, canvas: pygame.Surface, screen: pygame.Surface, shake_ox: int, shake_oy: int) -> None:
        if self.zoom <= 1.003:
            screen.fill((16, 18, 22))
            screen.blit(canvas, (shake_ox, shake_oy))
            return
        crop_w = int(self.w / self.zoom)
        crop_h = int(self.h / self.zoom)
        left = max(0, min(self.w - crop_w, int(self.cx - crop_w * 0.5)))
        top = max(0, min(self.h - crop_h, int(self.cy - crop_h * 0.5)))
        sub = canvas.subsurface(pygame.Rect(left, top, crop_w, crop_h))
        zoomed = pygame.transform.smoothscale(sub, (self.w, self.h))
        screen.fill((16, 18, 22))
        screen.blit(zoomed, (shake_ox, shake_oy))

    def world_to_screen(self, wx: float, wy: float, fw: int = 640, fh: int = 360) -> tuple[float, float]:
        """Project world (1280x720) coordinates through the active dynamic zoom/pan into screen pixels!"""
        if self.zoom <= 1.003:
            return wx, wy
        crop_w = max(64, int(fw / self.zoom))
        crop_h = max(36, int(fh / self.zoom))
        fx = self.cx * (fw / float(self.w))
        fy = self.cy * (fh / float(self.h))
        left = max(0, min(fw - crop_w, int(fx - crop_w * 0.5)))
        top = max(0, min(fh - crop_h, int(fy - crop_h * 0.5)))
        sx = ((wx * (fw / float(self.w))) - left) * (self.w / float(crop_w))
        sy = ((wy * (fh / float(self.h))) - top) * (self.h / float(crop_h))
        return sx, sy

    def blit_32bit_to_screen(self, fb32: pygame.Surface, screen: pygame.Surface, shake_ox: int, shake_oy: int) -> None:
        """Crisp 32-bit arcade 640x360 -> 1280x720 nearest-neighbor upscale with smooth dynamic zoom!"""
        fw, fh = fb32.get_size()
        screen.fill((12, 14, 18))
        if self.zoom <= 1.003:
            scaled = pygame.transform.scale(fb32, (self.w, self.h))
            screen.blit(scaled, (shake_ox, shake_oy))
            return
        crop_w = max(64, int(fw / self.zoom))
        crop_h = max(36, int(fh / self.zoom))
        fx = self.cx * (fw / float(self.w))
        fy = self.cy * (fh / float(self.h))
        left = max(0, min(fw - crop_w, int(fx - crop_w * 0.5)))
        top = max(0, min(fh - crop_h, int(fy - crop_h * 0.5)))
        sub = fb32.subsurface(pygame.Rect(left, top, crop_w, crop_h))
        zoomed = pygame.transform.scale(sub, (self.w, self.h))
        screen.blit(zoomed, (shake_ox, shake_oy))
