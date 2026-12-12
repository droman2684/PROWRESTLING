"""Lightweight 3D-Projected Combat Contact Micro-VFX (Impact Flash, Sweat Spray, Slam Dust).

Visual-only presentation layer rendered cleanly onto the 2D broadcast overlay surface using
the active 3D Camera's exact projection (`sim_bridge.project`). Zero gameplay coupling.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import List, Tuple

import pygame


@dataclass
class _Particle:
    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    age: float
    life: float
    size: float
    color: Tuple[int, int, int]
    gravity: float = 340.0
    kind: str = "droplet"   # "droplet" | "dust"


@dataclass
class _RingBurst:
    x: float
    y: float
    z: float
    age: float
    life: float
    r0: float
    r1: float
    color: Tuple[int, int, int]
    flat_mat: bool = False
    spokes: int = 0


class ImpactVFXManager:
    """Manages short-lived strike starbursts, directional sweat spray, block sparks, and mat dust."""

    def __init__(self, seed: int = 1991) -> None:
        self.particles: List[_Particle] = []
        self.rings: List[_RingBurst] = []
        self._rng = random.Random(seed)

    def clear(self) -> None:
        self.particles.clear()
        self.rings.clear()

    def spawn_strike_impact(
        self,
        world_pos: Tuple[float, float, float],
        dir_xy: Tuple[float, float] = (1.0, 0.0),
        heavy: bool = False,
        counter: bool = False,
        blocked: bool = False,
    ) -> None:
        x, y, z = float(world_pos[0]), float(world_pos[1]), float(world_pos[2])
        dx, dy = float(dir_xy[0]), float(dir_xy[1])
        dn = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dn, dy / dn

        if blocked:
            self.rings.append(_RingBurst(
                x=x, y=y, z=z, age=0.0, life=0.14,
                r0=4.0, r1=18.0 if heavy else 13.0,
                color=(135, 220, 255), flat_mat=False, spokes=6,
            ))
            for _ in range(5):
                ang = self._rng.uniform(0.0, 2.0 * math.pi)
                spd = self._rng.uniform(35.0, 80.0)
                self.particles.append(_Particle(
                    x=x, y=y, z=z,
                    vx=math.cos(ang) * spd, vy=math.sin(ang) * spd, vz=self._rng.uniform(10.0, 55.0),
                    age=0.0, life=self._rng.uniform(0.10, 0.18),
                    size=2.2, color=(180, 235, 255), gravity=160.0, kind="droplet",
                ))
            return

        # Radial impact starburst flash (WRC11.4: Settings > FLASHES: REDUCED shortens it, OFF drops it)
        col = (255, 92, 64) if counter else ((255, 214, 92) if heavy else (255, 244, 198))
        try:
            import accessibility as _ACC
            fl = _ACC.flash_mult()
        except Exception:
            fl = 1.0
        if fl > 0.0:
            self.rings.append(_RingBurst(
                x=x, y=y, z=z, age=0.0, life=(0.18 if heavy else 0.13) * (1.0 if fl >= 1.0 else 0.5),
                r0=5.0, r1=28.0 if (heavy or counter) else 19.0,
                color=col, flat_mat=False, spokes=10 if (heavy or counter) else 6,
            ))

        # Directional sweat-spray droplets along impact vector
        count = 14 if (heavy or counter) else 8
        base_ang = math.atan2(uy, ux)
        for _ in range(count):
            spread = self._rng.uniform(-0.75, 0.75)
            spd = self._rng.uniform(55.0, 145.0 if heavy else 105.0)
            vz = self._rng.uniform(25.0, 95.0 if heavy else 65.0)
            self.particles.append(_Particle(
                x=x + self._rng.uniform(-2.0, 2.0),
                y=y + self._rng.uniform(-2.0, 2.0),
                z=z + self._rng.uniform(-2.0, 2.5),
                vx=math.cos(base_ang + spread) * spd,
                vy=math.sin(base_ang + spread) * spd,
                vz=vz,
                age=0.0, life=self._rng.uniform(0.18, 0.34 if heavy else 0.25),
                size=self._rng.uniform(2.0, 3.6 if heavy else 2.8),
                color=(242, 248, 255) if self._rng.random() < 0.72 else (255, 230, 150),
                gravity=360.0,
                kind="droplet",
            ))

    def spawn_slam_dust(
        self,
        world_pos: Tuple[float, float, float],
        heavy: bool = True,
    ) -> None:
        """Expanding canvas dust shockwave + chalk puffs on slams, stomps, and knockdowns."""
        x, y, z = float(world_pos[0]), float(world_pos[1]), float(world_pos[2])
        self.rings.append(_RingBurst(
            x=x, y=y, z=z + 0.8, age=0.0, life=0.34 if heavy else 0.24,
            r0=8.0, r1=48.0 if heavy else 32.0,
            color=(236, 236, 242), flat_mat=True, spokes=0,
        ))
        if heavy:
            self.rings.append(_RingBurst(
                x=x, y=y, z=z + 1.2, age=0.0, life=0.22,
                r0=4.0, r1=26.0,
                color=(255, 224, 128), flat_mat=True, spokes=8,
            ))
        count = 16 if heavy else 9
        for i in range(count):
            ang = (2.0 * math.pi * i / count) + self._rng.uniform(-0.18, 0.18)
            spd = self._rng.uniform(38.0, 98.0 if heavy else 68.0)
            self.particles.append(_Particle(
                x=x + math.cos(ang) * 4.0,
                y=y + math.sin(ang) * 4.0,
                z=z + 1.2,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                vz=self._rng.uniform(18.0, 56.0 if heavy else 38.0),
                age=0.0, life=self._rng.uniform(0.24, 0.42),
                size=self._rng.uniform(4.0, 7.5 if heavy else 5.5),
                color=(226, 230, 238),
                gravity=130.0,
                kind="dust",
            ))

    def spawn_wood_splinters(self, world_pos: Tuple[float, float, float]) -> None:
        """AAA-3: Announce table / wooden table shatter splinters & dust cloud."""
        x, y, z = float(world_pos[0]), float(world_pos[1]), float(world_pos[2])
        self.spawn_slam_dust((x, y, z), heavy=True)
        for _ in range(22):
            ang = self._rng.uniform(0.0, 2.0 * math.pi)
            spd = self._rng.uniform(55.0, 165.0)
            self.particles.append(_Particle(
                x=x + self._rng.uniform(-12.0, 12.0),
                y=y + self._rng.uniform(-12.0, 12.0),
                z=z + self._rng.uniform(4.0, 16.0),
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                vz=self._rng.uniform(65.0, 170.0),
                age=0.0, life=self._rng.uniform(0.45, 0.85),
                size=self._rng.uniform(3.0, 6.0),
                color=(188, 134, 72) if self._rng.random() < 0.7 else (126, 84, 42),
                gravity=390.0, kind="splinter",
            ))

    def spawn_stage_pyro(self, world_pos: Tuple[float, float, float], color=(255, 198, 72), count: int = 36) -> None:
        """AAA-3: Stage entrance pyro fountains & golden sparks rendered depth-tested in 3D."""
        x, y, z = float(world_pos[0]), float(world_pos[1]), float(world_pos[2])
        for _ in range(int(count)):
            ang = self._rng.uniform(0.0, 2.0 * math.pi)
            spd = self._rng.uniform(14.0, 62.0)
            self.particles.append(_Particle(
                x=x + self._rng.uniform(-6.0, 6.0),
                y=y + self._rng.uniform(-6.0, 6.0),
                z=z,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                vz=self._rng.uniform(120.0, 260.0),
                age=0.0, life=self._rng.uniform(0.45, 0.95),
                size=self._rng.uniform(3.2, 6.4),
                color=color if self._rng.random() < 0.75 else (255, 248, 224),
                gravity=210.0, kind="pyro",
            ))

    def gpu_particle_rows(self):
        """Export active 3D particles as (N, 8) float32 rows: (x, y, z, size_in, r, g, b, alpha)
        for depth-tested GPU billboard rendering inside WrestlingRenderer."""
        import numpy as np
        if not self.particles:
            return np.zeros((0, 8), dtype=np.float32)
        rows = []
        for p in self.particles:
            k = max(0.0, min(1.0, p.age / max(1e-4, p.life)))
            a = (0.72 if p.kind == "dust" else 0.95) * (1.0 - k)
            if a <= 0.02:
                continue
            sz = p.size * (1.2 + 0.8 * k if p.kind == "dust" else (1.0 - 0.35 * k))
            emissive = 2.2 if p.kind == "pyro" else 1.0
            rows.append((
                p.x, p.y, p.z, sz,
                p.color[0] / 255.0 * emissive,
                p.color[1] / 255.0 * emissive,
                p.color[2] / 255.0 * emissive,
                a,
            ))
        if not rows:
            return np.zeros((0, 8), dtype=np.float32)
        return np.asarray(rows, dtype=np.float32)

    def update(self, dt: float) -> None:
        dt = max(0.0, float(dt))
        alive_p: List[_Particle] = []
        for p in self.particles:
            p.age += dt
            if p.age >= p.life:
                continue
            drag = 0.90 if p.kind == "dust" else 0.96
            p.vx *= drag ** (dt * 60.0)
            p.vy *= drag ** (dt * 60.0)
            p.vz -= p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.z += p.vz * dt
            alive_p.append(p)
        self.particles = alive_p

        alive_r: List[_RingBurst] = []
        for r in self.rings:
            r.age += dt
            if r.age < r.life:
                alive_r.append(r)
        self.rings = alive_r

    def draw(self, surface: pygame.Surface, cam) -> int:
        """Project and draw active bursts/particles onto `surface`. Returns count drawn."""
        if not self.rings and not self.particles:
            return 0
        from render3d.sim_bridge import project
        size = surface.get_size()
        layer = pygame.Surface(size, pygame.SRCALPHA)
        drawn = 0

        for r in self.rings:
            k = max(0.0, min(1.0, r.age / max(1e-4, r.life)))
            ease = 1.0 - (1.0 - k) ** 2
            rad_in = r.r0 + (r.r1 - r.r0) * ease
            alpha = int(230 * (1.0 - k))
            if alpha <= 4:
                continue
            col = (*r.color, alpha)
            if r.flat_mat:
                pts = []
                for seg in range(18):
                    a = 2.0 * math.pi * seg / 18.0
                    px, py = project(cam, size, r.x + math.cos(a) * rad_in, r.y + math.sin(a) * rad_in, r.z)
                    pts.append((int(px), int(py)))
                pygame.draw.polygon(layer, col, pts, max(1, int(3 * (1.0 - k) + 1)))
            else:
                cx, cy = project(cam, size, r.x, r.y, r.z)
                edge_x, _ = project(cam, size, r.x + rad_in, r.y, r.z)
                pr = max(3, int(abs(edge_x - cx)))
                pygame.draw.circle(layer, col, (int(cx), int(cy)), pr, max(1, int(3 * (1.0 - k) + 1)))
                if r.spokes > 0:
                    for s_i in range(r.spokes):
                        a = (2.0 * math.pi * s_i / r.spokes) + 0.3
                        x0 = int(cx + math.cos(a) * pr * 0.45)
                        y0 = int(cy + math.sin(a) * pr * 0.45)
                        x1 = int(cx + math.cos(a) * pr * 1.45)
                        y1 = int(cy + math.sin(a) * pr * 1.45)
                        pygame.draw.line(layer, col, (x0, y0), (x1, y1), 2)
            drawn += 1

        for p in self.particles:
            k = max(0.0, min(1.0, p.age / max(1e-4, p.life)))
            alpha = int((175 if p.kind == "dust" else 235) * (1.0 - k))
            if alpha <= 4:
                continue
            sx, sy = project(cam, size, p.x, p.y, p.z)
            rad = max(1, int(p.size * (1.0 + 0.65 * k if p.kind == "dust" else (1.0 - 0.35 * k))))
            pygame.draw.circle(layer, (*p.color, alpha), (int(sx), int(sy)), rad)
            drawn += 1

        if drawn:
            surface.blit(layer, (0, 0))
        return drawn


_GLOBAL_VFX = ImpactVFXManager()


def global_vfx() -> ImpactVFXManager:
    return _GLOBAL_VFX


def reset_global_vfx() -> None:
    """WRC8.4: a new match starts with no particles left from the last one."""
    global _GLOBAL_VFX
    _GLOBAL_VFX = ImpactVFXManager()
