"""Broadcast camera director: high 3/4 orthographic view that follows the action and zooms.

Keeps the fixed broadcast angle (azimuth/elevation) like the reference footage, and only pans
and zooms:
  - target = centre of the focus points (the wrestlers), pulled slightly toward the ring centre
    while the action is inside the ring so the ring stays framed;
  - zoom = enough to frame every focus point with a margin, between MIN and MAX half-heights;
  - outside the ring the pull toward centre is released and the floor is framed;
  - critically damped springs on target and zoom (no snapping, no overshoot).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from render3d import ring_spec as RS
from render3d.renderer import Camera

MIN_HALF_H = 86.0        # tightest framing (inches of half-height): wrestlers ~1/3 of the screen
MAX_HALF_H = 220.0       # widest framing
OUTSIDE_EXTRA = 26.0     # extra half-height when any focus point is outside the ring
MARGIN = 40.0            # inches kept around the focus points
CENTER_PULL_IN = 0.10    # pull toward ring centre while everyone is in the ring
FOLLOW_HZ = 1.6          # pan spring natural frequency
ZOOM_HZ = 0.9            # zoom spring natural frequency
TARGET_Z = RS.MAT_H + 30.0
TARGET_LIMIT = RS.BARRICADE_DIST - 40.0


@dataclass
class _Spring:
    x: float
    v: float = 0.0

    def step(self, goal: float, hz: float, dt: float) -> float:
        w = 2.0 * math.pi * hz
        # critically damped: x'' = w^2 (goal - x) - 2 w x'
        a = w * w * (goal - self.x) - 2.0 * w * self.v
        self.v += a * dt
        self.x += self.v * dt
        return self.x


class CameraDirector:
    def __init__(self, cam: Camera | None = None, aspect: float = 16 / 9) -> None:
        self.cam = cam or Camera(half_height=MIN_HALF_H + 10.0)
        self.aspect = aspect
        self.sx = _Spring(self.cam.target[0])
        self.sy = _Spring(self.cam.target[1])
        self.sz = _Spring(self.cam.half_height)
        self.sh = _Spring(self.cam.target[2])

    def _screen_extent(self, points):
        """Half-width/half-height (inches) the points span in the camera's screen axes."""
        az = math.radians(self.cam.azimuth_deg)
        el = math.radians(self.cam.elevation_deg)
        rx, ry = -math.sin(az), math.cos(az)                     # screen right on the ground plane
        fx, fy = -math.cos(az), -math.sin(az)                    # into the screen on the ground plane
        us = [px * rx + py * ry for px, py, _ in points]
        vs = [(px * fx + py * fy) * math.sin(el) + pz * math.cos(el) for px, py, pz in points]
        return (max(us) - min(us)) / 2.0, (max(vs) - min(vs)) / 2.0

    def goal(self, points):
        if not points:
            return 0.0, 0.0, MIN_HALF_H, TARGET_Z
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        inside = all(max(abs(p[0]), abs(p[1])) < RS.APRON_HALF for p in points)
        pull = CENTER_PULL_IN if inside else 0.0
        cx, cy = cx * (1.0 - pull), cy * (1.0 - pull)
        lim = TARGET_LIMIT
        cx, cy = max(-lim, min(lim, cx)), max(-lim, min(lim, cy))
        pts3 = [(p[0], p[1], p[2] + 70.0) for p in points] + [(p[0], p[1], p[2]) for p in points]
        hw, hh = self._screen_extent(pts3)
        half_h = max(MIN_HALF_H, hh + MARGIN, (hw + MARGIN) / self.aspect)
        if not inside:
            half_h += OUTSIDE_EXTRA          # floor fights: show more of the ringside area
        cz = sum(p[2] for p in points) / len(points) + 30.0    # aim at chest height of the action
        return cx, cy, min(MAX_HALF_H, half_h), cz

    def update(self, dt: float, points) -> Camera:
        gx, gy, gz, gh = self.goal(points)
        x = self.sx.step(gx, FOLLOW_HZ, dt)
        y = self.sy.step(gy, FOLLOW_HZ, dt)
        z = self.sz.step(gz, ZOOM_HZ, dt)
        h = self.sh.step(gh, FOLLOW_HZ, dt)
        from render3d import feel
        sx, sy, sz = feel.shake_offset()
        self.cam.target = (x + sx, y + sy, h + sz)
        self.cam.half_height = z * feel.zoom_scale()
        return self.cam

    def snap(self, points) -> Camera:
        gx, gy, gz, gh = self.goal(points)
        self.sx, self.sy, self.sz, self.sh = _Spring(gx), _Spring(gy), _Spring(gz), _Spring(gh)
        self.cam.target = (gx, gy, gh)
        self.cam.half_height = gz
        return self.cam
