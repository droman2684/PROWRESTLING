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

MIN_HALF_H = 86.0        # tightest framing (CLOSE preset; preserved for baseline gate compatibility)
MAX_HALF_H = 220.0       # widest framing
ZOOM_PRESETS: tuple[tuple[str, float], ...] = (
    ("CLOSE", 86.0),
    ("MEDIUM", 118.0),
    ("WIDE", 148.0),     # default: full-ring WrestleFest / Fire Pro broadcast view
)
DEFAULT_ZOOM_IDX = 2
# The game opens on the closest framing (wrestlers about as large as in the 2D game); F2 cycles the
# presets and the choice is remembered in game_settings.json. Headless renders and the visual gates
# keep DEFAULT_ZOOM_IDX (WIDE).
GAME_DEFAULT_ZOOM = "CLOSE"
ZOOM_SETTINGS_KEY = "camera3d"
# WRC29: the height the match is seen from; F8 (or the pause menu) switches, remembered like the zoom.
ANGLE_PRESETS: tuple[tuple[str, float], ...] = (
    ("CLASSIC", 40.0),   # the high three-quarter view
    ("TV", 18.0),        # low, from the front rows: tall lifts, the crowd behind
)
ANGLE_SETTINGS_KEY = "camera_angle3d"
# degrees the director adds for (a pin, a man up high, a finisher): the TV view rises for a pin, to see over the
# ropes, where the high view dips
ANGLE_MOVES = {"CLASSIC": (-7.5, 4.5, -4.0), "TV": (6.0, 3.0, 0.0)}


def _settings_path():
    from audio3d import _settings_path as _sp     # WRC15: the user data folder (not the code folder)
    return _sp()


def saved_zoom() -> str:
    """The zoom preset the game starts a match with."""
    import json
    names = {n for n, _ in ZOOM_PRESETS}
    try:
        v = str(json.loads(_settings_path().read_text(encoding="utf-8")).get(ZOOM_SETTINGS_KEY, "")).upper()
    except Exception:
        v = ""
    return v if v in names else GAME_DEFAULT_ZOOM


def save_zoom(name: str) -> str:
    return _save_setting(ZOOM_SETTINGS_KEY, name)


def saved_angle() -> str:
    """The camera angle the game starts a match with."""
    import json
    try:
        v = str(json.loads(_settings_path().read_text(encoding="utf-8")).get(ANGLE_SETTINGS_KEY, "")).upper()
    except Exception:
        v = ""
    return v if v in {n for n, _ in ANGLE_PRESETS} else ANGLE_PRESETS[0][0]


def save_angle(name: str) -> str:
    return _save_setting(ANGLE_SETTINGS_KEY, name)


def _save_setting(key: str, name: str) -> str:
    import json
    p = _settings_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        data[key] = str(name).upper()
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    return str(name).upper()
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
    def __init__(self, cam: Camera | None = None, aspect: float = 16 / 9, zoom_preset: str = "WIDE",
                 angle: str | None = None) -> None:
        self.zoom_idx = DEFAULT_ZOOM_IDX
        for i, (name, _val) in enumerate(ZOOM_PRESETS):
            if name == str(zoom_preset).upper():
                self.zoom_idx = i
                break
        self.cam = cam or Camera(half_height=self.min_half_h + 10.0)
        self.aspect = aspect
        self.sx = _Spring(self.cam.target[0])
        self.sy = _Spring(self.cam.target[1])
        self.sz = _Spring(self.cam.half_height)
        self.sh = _Spring(self.cam.target[2])
        self.s_az = _Spring(self.cam.azimuth_deg)
        self.s_el = _Spring(self.cam.elevation_deg)
        self._base_az = float(self.cam.azimuth_deg)
        self._base_el = float(self.cam.elevation_deg)
        self.angle_name = ANGLE_PRESETS[0][0]
        if angle is not None:
            self.set_angle(angle)
            self.s_el = _Spring(self._base_el)
            self.cam.elevation_deg = self._base_el
            self._set_tv()

    def set_projection(self, mode: str = "perspective", fov_deg: float = 30.0) -> str:
        """Switch between 'ortho' (classic broadcast) and 'perspective' (telephoto 28-34 deg TV lens)."""
        self.cam.projection = "perspective" if str(mode).lower() == "perspective" else "ortho"
        self.cam.fov_deg = max(22.0, min(48.0, float(fov_deg)))
        return self.cam.projection

    def toggle_projection(self) -> str:
        nxt = "ortho" if getattr(self.cam, "projection", "ortho") == "perspective" else "perspective"
        return self.set_projection(nxt)

    def set_angle(self, name: str) -> str:
        """CLASSIC or TV; the camera swings there over about half a second."""
        for n, el in ANGLE_PRESETS:
            if n == str(name).upper():
                self.angle_name, self._base_el = n, el
        return self.angle_name

    def cycle_angle(self) -> str:
        names = [n for n, _ in ANGLE_PRESETS]
        return self.set_angle(names[(names.index(self.angle_name) + 1) % len(names)])

    def _set_tv(self) -> None:
        """How far the camera is into the TV view (the renderer clears the near stands and dims the far ones)."""
        hi, lo = ANGLE_PRESETS[0][1], ANGLE_PRESETS[1][1]
        k = (hi - self.cam.elevation_deg) / (hi - lo)
        if self.angle_name == "TV":
            self.cam.tv = max(0.0, min(1.0, k * 1.5))
        else:
            self.cam.tv = max(0.0, min(float(self.cam.tv), (k - 0.35) * 1.5))

    @property
    def zoom_name(self) -> str:
        return ZOOM_PRESETS[self.zoom_idx][0]

    @property
    def min_half_h(self) -> float:
        return ZOOM_PRESETS[self.zoom_idx][1]

    def set_zoom(self, preset: str) -> str:
        for i, (name, _val) in enumerate(ZOOM_PRESETS):
            if name == str(preset).upper():
                self.zoom_idx = i
                break
        return self.zoom_name

    def cycle_zoom(self) -> str:
        self.zoom_idx = (self.zoom_idx + 1) % len(ZOOM_PRESETS)
        return self.zoom_name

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
            return 0.0, 0.0, self.min_half_h, TARGET_Z
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        inside = all(max(abs(p[0]), abs(p[1])) < RS.APRON_HALF for p in points)
        pull = CENTER_PULL_IN if inside else 0.0
        cx, cy = cx * (1.0 - pull), cy * (1.0 - pull)
        lim = TARGET_LIMIT
        cx, cy = max(-lim, min(lim, cx)), max(-lim, min(lim, cy))
        pts3 = [(p[0], p[1], p[2] + 70.0) for p in points] + [(p[0], p[1], p[2]) for p in points]
        hw, hh = self._screen_extent(pts3)
        half_h = max(self.min_half_h, hh + MARGIN, (hw + MARGIN) / self.aspect)
        if not inside:
            half_h += OUTSIDE_EXTRA          # floor fights: show more of the ringside area
        cz = sum(p[2] for p in points) / len(points) + 30.0    # aim at chest height of the action
        return cx, cy, min(MAX_HALF_H, half_h), cz

    def update(self, dt: float, points, sim=None) -> Camera:
        gx, gy, gz, gh = self.goal(points)
        az_goal, el_goal = self._base_az, self._base_el
        zoom_mul = 1.0
        d_pin, d_high, d_fin = ANGLE_MOVES[self.angle_name]
        # AAA-3: Multi-angle Broadcast CameraDirector cuts (pin low-angle, top-rope lift, finisher punch)
        if sim is not None:
            m = getattr(sim, "match", None)
            pin = m.active_pin_or_sub() if (m is not None and hasattr(m, "active_pin_or_sub")) else None
            ws = getattr(sim, "wrestlers", ())
            if pin is not None and pin.kind == "pin" and int(getattr(pin, "pin_count", 0)) >= 1:
                el_goal = self._base_el + d_pin
                zoom_mul = 0.86
            elif any(str(getattr(w, "state", "")) in ("top_rope", "dive", "cage_top") for w in ws):
                el_goal = self._base_el + d_high
                zoom_mul = 1.08
            elif any(str(getattr(w, "state", "")) == "throw_atk" and float(getattr(w, "momentum", 0.0)) <= 1.0
                     and float(getattr(w, "state_time", 9.0)) < 0.85 for w in ws):
                el_goal = self._base_el + d_fin
                zoom_mul = 0.90
        x = self.sx.step(gx, FOLLOW_HZ, dt)
        y = self.sy.step(gy, FOLLOW_HZ, dt)
        z = self.sz.step(gz * zoom_mul, ZOOM_HZ, dt)
        h = self.sh.step(gh, FOLLOW_HZ, dt)
        self.cam.azimuth_deg = self.s_az.step(az_goal, 1.4, dt)
        self.cam.elevation_deg = self.s_el.step(el_goal, 1.4, dt)
        self._set_tv()
        from render3d import feel
        sx, sy, sz = feel.shake_offset()
        self.cam.target = (x + sx, y + sy, h + sz)
        self.cam.half_height = z * feel.zoom_scale()
        return self.cam

    def snap(self, points) -> Camera:
        gx, gy, gz, gh = self.goal(points)
        self.sx, self.sy, self.sz, self.sh = _Spring(gx), _Spring(gy), _Spring(gz), _Spring(gh)
        self.s_az, self.s_el = _Spring(self._base_az), _Spring(self._base_el)
        self.cam.azimuth_deg = self._base_az
        self.cam.elevation_deg = self._base_el
        self._set_tv()
        self.cam.target = (gx, gy, gh)
        self.cam.half_height = gz
        return self.cam
