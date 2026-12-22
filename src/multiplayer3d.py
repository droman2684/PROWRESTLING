"""AAA-5: Local 2P/4P Multiplayer Input Hub, Left-Stick Menu Navigation & Remappable Controls."""
from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from pathlib import Path
from typing import Any

import pygame

CONTROL_MODES: tuple[str, ...] = ("1P_CPU", "1P_2P", "2P_COOP_TAG", "CPU_CPU")
CONTROL_MODE_LABELS: dict[str, str] = {
    "1P_CPU": "1P vs CPU",
    "1P_2P": "1P vs 2P (LOCAL)",
    "2P_COOP_TAG": "2P CO-OP TAG",
    "CPU_CPU": "CPU vs CPU (WATCH)",
}

RUMBLE_SIZES: tuple[int, ...] = (10, 20, 30)
RUMBLE_INTERVALS: tuple[str, ...] = ("15s FAST", "30s OFFICIAL", "60s CLASSIC")
RUMBLE_ENTRIES: tuple[str, ...] = ("#1 IRONMAN", "#10 MID-CARD", "#20 LATE DRAW", "RANDOM")


def cycle_control_mode(cur: str, step: int = 1) -> str:
    idx = CONTROL_MODES.index(cur) if cur in CONTROL_MODES else 0
    return CONTROL_MODES[(idx + int(step)) % len(CONTROL_MODES)]


def seat_pads(players: int, pad_count: int) -> list[int | None]:
    """Which controller (pygame index) each player of a 1-4 player match uses; None = keyboard or nothing.

    With a pad each, pad N is player N. With fewer, the two keyboard players (P1, P2) give theirs up so
    P3 and P4 have one: 4 players need 2 pads (WRC22)."""
    n = max(1, min(4, int(players)))
    shift = max(0, min(2, n - int(pad_count))) if n > 1 else 0
    return [(i - shift) if 0 <= i - shift < pad_count else None for i in range(n)]


def seat_label(player: int, pad: int | None) -> str:
    keys = ("KEYBOARD: WASD / ARROWS", "KEYBOARD: IJKL + U O P")
    if pad is not None:
        return f"CONTROLLER {pad + 1}" + (" OR KEYBOARD" if player < 2 else "")
    return keys[player] if player < 2 else "NEEDS A CONTROLLER"


class MenuStickRepeater:
    """Left analog stick directional menu navigation with deadzone + repeat debounce + LT/RT tab switch."""

    DEADZONE = 0.55
    INITIAL_DELAY = 0.28
    REPEAT_RATE = 0.11

    def __init__(self) -> None:
        self._held_dir: str = ""
        self._timer: float = 0.0
        self._lt_down: bool = False
        self._rt_down: bool = False

    def poll(self, pad, dt: float) -> list[str]:
        """Return synthetic menu press names ('left','right','up','down','tab_prev','tab_next') for this frame."""
        if pad is None:
            self._held_dir = ""
            return []
        out: list[str] = []
        try:
            ax = float(pad.get_axis(0)) if pad.get_numaxes() >= 1 else 0.0
            ay = float(pad.get_axis(1)) if pad.get_numaxes() >= 2 else 0.0
        except Exception:
            ax, ay = 0.0, 0.0
        cur = ""
        if abs(ax) > self.DEADZONE or abs(ay) > self.DEADZONE:
            if abs(ax) >= abs(ay):
                cur = "right" if ax > 0 else "left"
            else:
                cur = "down" if ay > 0 else "up"
        if cur != self._held_dir:
            self._held_dir = cur
            if cur:
                out.append(cur)
                self._timer = self.INITIAL_DELAY
        elif cur:
            self._timer -= float(dt)
            if self._timer <= 0.0:
                out.append(cur)
                self._timer = self.REPEAT_RATE

        # LT (axis 4) / RT (axis 5) tab switching on standard XInput pads
        try:
            n_ax = pad.get_numaxes()
            lt = float(pad.get_axis(4)) > 0.45 if n_ax >= 5 else False
            rt = float(pad.get_axis(5)) > 0.45 if n_ax >= 6 else False
            if lt and not self._lt_down:
                out.append("tab_prev")
            if rt and not self._rt_down:
                out.append("tab_next")
            self._lt_down, self._rt_down = lt, rt
        except Exception:
            pass
        return out


class LocalMultiplayerHub:
    """Manages up to 4 local controllers + P2 keyboard fallback (IJKL + U/O/P/;) cleanly."""

    def __init__(self) -> None:
        self.pads: list[Any] = []
        self.refresh_pads()

    def refresh_pads(self) -> list[Any]:
        out = []
        try:
            cnt = pygame.joystick.get_count() if pygame.joystick.get_init() else 0
            for i in range(min(4, cnt)):
                j = pygame.joystick.Joystick(i)
                if not j.get_init():
                    j.init()
                out.append(j)
        except Exception:
            pass
        self.pads = out
        return out

    def pad_for(self, player_idx: int):
        if 0 <= player_idx < len(self.pads):
            return self.pads[player_idx]
        return None

    def player_for_event(self, ev, seats) -> str:
        """The player whose controller sent this button event ("" = a pad nobody in the match uses)."""
        iid = getattr(ev, "instance_id", None)
        for i, k in enumerate(seats):
            pad = self.pad_for(k) if k is not None else None
            if pad is not None and pad.get_instance_id() == iid:
                return f"P{i + 1}"
        return ""

    def read_pad_held(self, pad, cam=None, deadzone: float = 0.22) -> tuple[float, float, bool]:
        """A pad-only player's (P3 / P4) held movement & guard."""
        if pad is None:
            return 0.0, 0.0, False
        from sim_core import read_gamepad_axes_clean
        try:
            kx, ky, guard = read_gamepad_axes_clean(pad, deadzone)
        except Exception:
            return 0.0, 0.0, False
        if cam is not None:
            from render3d import sim_bridge as SB
            kx, ky = SB.stick_to_sim(kx, ky, cam)
        return kx, ky, guard

    def read_p2_held(self, keys, cam=None, deadzone: float = 0.22, pad_idx: int | None = 1) -> tuple[float, float, bool]:
        """Read Player 2 held movement & guard from his pad (#2 by default) OR Keyboard (IJKL + RShift)."""
        kx = (1.0 if keys[pygame.K_l] else 0.0) - (1.0 if keys[pygame.K_j] else 0.0)
        ky = (1.0 if keys[pygame.K_k] else 0.0) - (1.0 if keys[pygame.K_i] else 0.0)
        guard = bool(keys[pygame.K_RSHIFT])
        pad2 = self.pad_for(pad_idx) if pad_idx is not None else None
        if pad2 is not None:
            try:
                from sim_core import read_gamepad_axes_clean
                px, py, pg_g = read_gamepad_axes_clean(pad2, deadzone)
                if abs(px) + abs(py) > abs(kx) + abs(ky):
                    kx, ky = px, py
                guard = guard or pg_g
            except Exception:
                pass
        if cam is not None:
            from render3d import sim_bridge as SB
            kx, ky = SB.stick_to_sim(kx, ky, cam)
        return kx, ky, guard

    @staticmethod
    def p2_action_for_key(key: int) -> str | None:
        """Default P2 keyboard action bindings (U=Punch A, O=Kick B, P=Grapple X, ;=Ropes Y, '=Finisher, [=Ring)."""
        return {
            pygame.K_u: "A",
            pygame.K_o: "B",
            pygame.K_p: "X",
            pygame.K_SEMICOLON: "Y",
            pygame.K_QUOTE: "FIN",
            pygame.K_LEFTBRACKET: "RING",
            pygame.K_RIGHTBRACKET: "TAUNT",
        }.get(key)


@dataclass
class ControlsConfig:
    """Serializable per-action P1 key bindings persisted to controls.json."""
    A: int = pygame.K_z
    B: int = pygame.K_x
    X: int = pygame.K_c
    Y: int = pygame.K_SPACE
    FIN: int = pygame.K_f
    RING: int = pygame.K_e
    GUARD: int = pygame.K_LSHIFT
    TAUNT: int = pygame.K_q

    @staticmethod
    def path() -> Path:
        try:
            from app_paths import resolve_save_path
            return Path(resolve_save_path("controls.json"))
        except Exception:
            return Path(__file__).resolve().parents[1] / "controls.json"

    def save(self, custom_path: Path | None = None) -> None:
        p = custom_path or self.path()
        try:
            p.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except Exception:
            pass

    @classmethod
    def load(cls, custom_path: Path | None = None) -> "ControlsConfig":
        p = custom_path or cls.path()
        try:
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                return cls(**{k: int(d.get(k, getattr(cls, k))) for k in cls.__dataclass_fields__})
        except Exception:
            pass
        return cls()

    def rebind(self, action: str, key_code: int) -> bool:
        if action in self.__dataclass_fields__:
            setattr(self, action, int(key_code))
            return True
        return False

    def reset_defaults(self) -> None:
        fresh = ControlsConfig()
        for k in self.__dataclass_fields__:
            setattr(self, k, getattr(fresh, k))
