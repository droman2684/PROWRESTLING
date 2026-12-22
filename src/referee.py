"""Traditional 32-Bit Arcade 15-Frame Referee entity: circles ring, avoids wrestlers, takes Ref Bumps & slaps mat 1-2-3!"""
import math
import pygame

from depth_3d_fx import (
    compute_arena_light_params,
    compute_shadow_shear_bucket,
    get_lit_sprite_32,
    get_pose_shadow_32,
)

_REF_SHADOW_CACHE: dict[tuple[int, int, bool], pygame.Surface] = {}


# WRC29: the broadcast camera sits at azimuth -62 deg; in sim axes (y down the screen) this points away from it.
# The referee works from there, so he is not between the camera and a pin.
FAR_X, FAR_Y = -0.469, -0.883


class Referee:
    def __init__(self, anims: dict | None = None) -> None:
        self.anims = anims
        self.x = 640.0
        self.y = 285.0
        self.prev_x = self.x
        self.prev_y = self.y
        self.facing = "R"
        self.facing_angle = 0.0
        self.state = "idle"
        self.anim_time = 0.0
        self.anim_dist = 0.0
        self.slap_timer = 0.0
        self.rope_break_timer = 0.0
        self.bump_timer = 0.0
        self.bump_vx = 0.0
        self.dq_warnings: dict[int, int] = {}

    @property
    def is_bumped(self) -> bool:
        return self.bump_timer > 0.0

    def is_watching(self, target_x: float, target_y: float) -> bool:
        """True if the Referee is upright and target lies within their 110-deg forward 360° vision cone."""
        if self.is_bumped or self.state == "bumped":
            return False
        dx = float(target_x) - float(self.x)
        dy = float(target_y) - float(self.y)
        dist = math.hypot(dx, dy)
        if dist < 36.0:
            return True
        ang = getattr(self, "facing_angle", 0.0 if self.facing == "R" else math.pi)
        fx, fy = math.cos(ang), math.sin(ang)
        dot = (dx * fx + dy * fy) / dist
        # 110-deg total cone (±55 deg from facing vector): cos(55 deg) ~= 0.5736
        return dot >= 0.5736

    def is_looking_at(self, target) -> bool:
        """Convenience wrapper around `is_watching(target.x, target.y)` for Pack 05 rope-cheat checks."""
        if target is None:
            return False
        return self.is_watching(float(getattr(target, "x", 640.0)), float(getattr(target, "y", 360.0)))

    def snapshot_prev(self) -> None:
        self.prev_x = self.x
        self.prev_y = self.y

    def reset_match(self) -> None:
        self.x, self.y, self.state = 640.0, 275.0, "idle"
        self.prev_x, self.prev_y = self.x, self.y
        self.facing = "R"
        self.facing_angle = 0.0
        self.bump_timer = 0.0
        self.bump_vx = 0.0
        self.slap_timer = 0.0
        self.rope_break_timer = 0.0
        self.dq_warnings.clear()

    def trigger_slap(self) -> None:
        self.state = "slap_down"
        self.slap_timer = 0.42

    def trigger_rope_break(self) -> None:
        """Signal an official Rope Break arm wave using the dedicated rope_break sprite."""
        self.rope_break_timer = 0.95
        self.slap_timer = 0.0
        self.state = "rope_break"

    def trigger_bump(self, push_dir: float = 1.0, duration: float | None = None) -> None:
        """Knock the Referee dazed onto the mat (3.2s light bump, or 9.5s dramatic heavy Ref Bump!)."""
        self.bump_timer = float(duration) if duration is not None else 3.2
        self.bump_vx = (1.0 if push_dir >= 0 else -1.0) * 240.0
        self.slap_timer = 0.0
        self.rope_break_timer = 0.0
        self.state = "bumped"

    def update(self, dt: float, wrestlers: list, ref_mode: str, anchor_x: float, anchor_y: float, ring) -> None:
        self.anim_time += dt
        if self.slap_timer > 0.0:
            self.slap_timer = max(0.0, self.slap_timer - dt)
        if self.rope_break_timer > 0.0:
            self.rope_break_timer = max(0.0, self.rope_break_timer - dt)

        if self.bump_timer > 0.0:
            self.bump_timer = max(0.0, self.bump_timer - dt)
            self.x += self.bump_vx * dt
            self.bump_vx *= 0.84
            min_x, max_x = ring.bounds_at_y(self.y)
            self.x = max(min_x + 16.0, min(max_x - 16.0, self.x))
            self.y = max(ring.min_y + 8.0, min(ring.max_y - 8.0, self.y))
            self.state = "bumped" if self.bump_timer > 0.55 else "kneel"
            return

        if ref_mode == "victory":
            # Walk smoothly toward the victorious superstar to raise their hand!
            goal_x = anchor_x - 58.0 if anchor_x > 640.0 else anchor_x + 58.0
            goal_y = max(ring.min_y + 12.0, min(ring.max_y - 12.0, anchor_y - 6.0))
            dx, dy = goal_x - self.x, goal_y - self.y
            dist = math.hypot(dx, dy)
            if dist > 18.0:
                step = min(dist, 195.0 * dt)
                self.x += (dx / dist) * step
                self.y += (dy / dist) * step
                self.anim_dist += step
                min_x, max_x = ring.bounds_at_y(self.y)
                self.x = max(min_x + 12.0, min(max_x - 12.0, self.x))
                self.y = max(ring.min_y + 6.0, min(ring.max_y - 6.0, self.y))
                self.facing = "R" if dx >= 0.0 else "L"
                self.state = "walk"
            else:
                self.facing = "R" if anchor_x >= self.x else "L"
                self.state = "victory"
            return

        watch_x, watch_y = anchor_x, anchor_y
        allow_outside = False
        if ref_mode == "pin":
            min_ax, max_ax = ring.bounds_at_y(anchor_y)
            outside_pin = (
                anchor_x < min_ax - 12.0 or anchor_x > max_ax + 12.0
                or anchor_y < ring.min_y - 12.0 or anchor_y > ring.max_y + 12.0
            )
            if outside_pin:
                allow_outside = True
                goal_x = anchor_x - 76.0 if anchor_x > 640.0 else anchor_x + 76.0
                goal_y = anchor_y - 26.0
                speed = 320.0
            else:
                # WRC8.2: kneel close beside the cover (95 px, about 35 in); the 2D-era spot 92 px to the side and 34 back was across the ring in 3D
                vx, vy = self.x - anchor_x, self.y - anchor_y
                dv = math.hypot(vx, vy)
                if dv < 1.0:
                    vx, vy, dv = (-1.0 if anchor_x > 640 else 1.0), 0.0, 1.0
                ux, uy = vx / dv, vy / dv
                # beside the pinned man's torso, square to his body (his facing runs along it in the
                # 3D sim), on the far side from the camera: clear of the head and the legs
                vic = min(wrestlers, key=lambda w: math.hypot(w.x - anchor_x, w.y - anchor_y), default=None)
                if vic is not None and getattr(vic, "free_facing", False) and math.hypot(vic.x - anchor_x, vic.y - anchor_y) < 60.0:
                    anchor_x, anchor_y = float(vic.x), float(vic.y)      # WRC30: beside the man, not where the cover began
                    fa = float(getattr(vic, "facing_angle", 0.0))
                    px, py = -math.sin(fa), math.cos(fa)
                    far = px * FAR_X + py * FAR_Y
                    if (far < 0.0) if abs(far) > 0.25 else (px * ux + py * uy < 0.0):
                        px, py = -px, -py
                    ux, uy = px, py
                goal_x = anchor_x + ux * 95.0
                goal_y = max(ring.min_y + 10.0, min(ring.max_y - 10.0, anchor_y + uy * 95.0))
                # WRC30: he sprints when the cover is across the ring, to be there for the one-count
                speed = 290.0 if math.hypot(goal_x - self.x, goal_y - self.y) < 150.0 else 400.0
            self.facing = "R" if anchor_x >= self.x else "L"
        elif ref_mode == "submission":
            min_ax, max_ax = ring.bounds_at_y(anchor_y)
            outside_sub = (
                anchor_x < min_ax - 12.0 or anchor_x > max_ax + 12.0
                or anchor_y < ring.min_y - 12.0 or anchor_y > ring.max_y + 12.0
            )
            if outside_sub:
                allow_outside = True
                goal_x = anchor_x - 72.0 if anchor_x > 640.0 else anchor_x + 72.0
                goal_y = anchor_y - 18.0
                speed = 280.0
            else:
                goal_x = anchor_x - 84.0 if anchor_x > 640 else anchor_x + 84.0
                goal_y = max(ring.min_y + 10.0, anchor_y - 18.0)
                speed = 240.0
            self.facing = "R" if anchor_x >= self.x else "L"
        elif ref_mode == "count_out":
            goal_y = ring.max_y - 18.0 if anchor_y >= 360.0 else ring.min_y + 20.0
            min_cx, max_cx = ring.bounds_at_y(goal_y)
            goal_x = max(min_cx + 48.0, min(max_cx - 48.0, anchor_x))
            speed = 190.0
            self.facing = "R" if anchor_x >= self.x else "L"
        else:
            in_ring = [w for w in wrestlers if not w.outside_ring and getattr(w, "role", "active") == "active"]
            if not in_ring:
                in_ring = wrestlers
            mid_x = sum(w.x for w in in_ring) / max(1, len(in_ring))
            mid_y = sum(w.y for w in in_ring) / max(1, len(in_ring))
            watch_x, watch_y = mid_x, mid_y
            goal_x = 640.0 + (-185.0 if mid_x > 640.0 else 185.0)
            goal_y = ring.min_y + 22.0 if mid_y > 335.0 else ring.max_y - 36.0
            if mid_y <= 335.0 and any(getattr(w, "free_facing", False) for w in in_ring):
                goal_y = max(ring.min_y + 22.0, mid_y - 10.0)      # WRC29: level with them, not in front of them
            speed = 158.0
            self.facing = "R" if mid_x >= self.x else "L"

        dx = goal_x - self.x
        dy = goal_y - self.y
        dist = math.hypot(dx, dy)
        moving = dist > 10.0
        if moving:
            step = min(dist, speed * dt)
            self.x += (dx / dist) * step
            self.y += (dy / dist) * step
            self.anim_dist += step

        if allow_outside and hasattr(ring, "clamp_ringside"):
            self.x, self.y = ring.clamp_ringside(self.x, self.y)
        else:
            min_x, max_x = ring.bounds_at_y(self.y)
            self.x = max(min_x + 12.0, min(max_x - 12.0, self.x))
            self.y = max(ring.min_y + 6.0, min(ring.max_y - 6.0, self.y))

        # Smooth continuous 360-deg facing angle toward watched action (feeds 110° vision cone!)
        wdx, wdy = watch_x - self.x, watch_y - self.y
        if abs(wdx) + abs(wdy) > 4.0:
            tgt_ang = math.atan2(wdy, wdx)
            cur_ang = getattr(self, "facing_angle", 0.0)
            diff = (tgt_ang - cur_ang + math.pi) % math.tau - math.pi
            max_turn = math.radians(260.0) * max(dt, 1.0 / 60.0)
            self.facing_angle = cur_ang + max(-max_turn, min(max_turn, diff))
            self.facing = "R" if math.cos(self.facing_angle) >= 0.0 else "L"

        if self.rope_break_timer > 0.0 and ref_mode not in ("pin", "submission"):
            self.state = "rope_break"
        elif ref_mode == "pin":
            if self.slap_timer > 0.14:
                self.state = "slap_down"
            elif self.slap_timer > 0.0:
                self.state = "kneel"
            elif moving and dist > 45.0:
                self.state = "run"
            else:
                # Smooth windup arc: kneel -> slap_up right before the next mat slap!
                self.state = "slap_up" if (self.anim_time % 0.88) > 0.36 else "kneel"
        elif ref_mode == "submission":
            self.state = "run" if (moving and dist > 45.0) else "sub_check"
        elif ref_mode == "count_out":
            self.state = "walk" if (moving and dist > 38.0) else "count_out"
        else:
            self.state = "walk" if moving else "idle"

    def draw_32(
        self,
        surf: pygame.Surface,
        mat_oy: float = 0.0,
        interp_alpha: float = 1.0,
        rim_color: tuple[int, int, int] = (232, 238, 250),
        effects_enabled: bool = True,
    ) -> None:
        """Draw crisp 32-bit 15-frame Referee directly onto native 640x360 framebuffer with 3D shadow & lighting."""
        if not self.anims:
            return
        if self.state == "bumped":
            if "hit" in self.anims:
                frame, foot_x = self.anims["hit"][self.facing][0]
            else:
                base_f, _ = self.anims.get("slap_down", self.anims["kneel"])[self.facing][0]
                rot_ang = 85 if self.facing == "R" else -85
                frame = pygame.transform.rotate(base_f, rot_ang)
                foot_x = frame.get_width() // 2
        else:
            frames = self.anims.get(self.state, self.anims["idle"])[self.facing]
            if len(frames) == 1:
                frame, foot_x = frames[0]
            elif self.state == "run":
                frame, foot_x = frames[int(self.anim_dist / (132.0 / float(len(frames)))) % len(frames)]
            elif self.state == "walk":
                frame, foot_x = frames[int(self.anim_dist / (112.0 / float(len(frames)))) % len(frames)]
            elif self.state == "slap_down":
                p = min(0.999, max(0.0, 1.0 - (self.slap_timer / 0.42)))
                frame, foot_x = frames[min(len(frames) - 1, int(p * len(frames)))]
            else:
                frame, foot_x = frames[int((self.anim_time / 0.80) * len(frames)) % len(frames)]

        a = max(0.0, min(1.0, float(interp_alpha)))
        if math.hypot(self.x - self.prev_x, self.y - self.prev_y) > 48.0:
            vx, vy = self.x, self.y
        else:
            vx = self.prev_x + (self.x - self.prev_x) * a
            vy = self.prev_y + (self.y - self.prev_y) * a
        rx = int(vx * 0.5)
        ry = int((vy + mat_oy) * 0.5)
        # Matched 3/4 Perspective Depth Scaling (0.85x back ropes -> 1.11x front ropes!)
        t_depth = max(0.0, min(1.0, (vy - 246.0) / 236.0))
        d_scale = round((0.85 + 0.26 * t_depth) * 50.0) / 50.0
        base_frame = frame
        fw = max(4, int(round(frame.get_width() * d_scale)))
        fh = max(4, int(round(frame.get_height() * d_scale)))
        foot_x = int(round(foot_x * d_scale))

        # 3D Projected Pose Silhouette Shadow + Tight Boot Contact AO
        is_bmp = (self.state == "bumped")
        shear_b = compute_shadow_shear_bucket(vx, vy)
        pose_sh, sh_pad = get_pose_shadow_32(base_frame, d_scale, shear_b, air_scale=1.0, is_flat=is_bmp)
        surf.blit(pose_sh, (rx - foot_x - sh_pad, ry - pose_sh.get_height() + 3))

        sw = max(8, int((52 if is_bmp else 34) * d_scale))
        sh = max(4, int((10 if is_bmp else 8) * d_scale))
        sh_key = (sw, sh, is_bmp)
        shadow = _REF_SHADOW_CACHE.get(sh_key)
        if shadow is None:
            shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (8, 10, 18, 64), (0, 0, sw, sh))
            if not is_bmp:
                pad_w = max(4, sw // 3)
                pygame.draw.ellipse(shadow, (6, 8, 14, 132), (3, sh // 2 - 2, pad_w, 4))
                pygame.draw.ellipse(shadow, (6, 8, 14, 132), (sw - pad_w - 3, sh // 2 - 2, pad_w, 4))
            if len(_REF_SHADOW_CACHE) < 128:
                _REF_SHADOW_CACHE[sh_key] = shadow
        surf.blit(shadow, (rx - sw // 2, ry - sh // 2))

        if effects_enabled:
            lb, rd = compute_arena_light_params(vx, vy, 0.0, outside_ring=False)
            frame = get_lit_sprite_32(base_frame, fw, fh, lb, rd, rim_color)
        elif abs(d_scale - 1.0) > 0.015:
            frame = pygame.transform.scale(base_frame, (fw, fh))

        surf.blit(frame, (rx - foot_x, ry - frame.get_height() + 3))
        if self.is_bumped:
            # Classic spinning arcade daze stars above bumped Referee!
            for k in range(3):
                ang = self.anim_time * 6.5 + k * (math.tau / 3.0)
                sx = rx + int(math.cos(ang) * 14)
                sy = ry - frame.get_height() - 2 + int(math.sin(ang) * 4)
                pygame.draw.circle(surf, (255, 226, 72), (sx, sy), 2)
