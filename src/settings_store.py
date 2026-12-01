"""Persistent player presentation, gameplay & audio settings store with atomic saves and safe validation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from typing import Any

ENTRANCE_MODES: tuple[str, ...] = ("FULL", "SHORT", "OFF")
CAMERA_MODES: tuple[str, ...] = ("ARCADE", "WIDE")
HUD_MODES: tuple[str, ...] = ("CLASSIC", "ALL")
AI_DIFF_OPTIONS: tuple[str, ...] = ("EASY", "NORMAL", "HARD")
DISPLAY_MODES: tuple[str, ...] = ("WINDOWED", "BORDERLESS", "FULLSCREEN")
GRAPPLE_LOADOUT_MODES: tuple[str, ...] = ("CLASSIC", "SIGNATURE")
MATCH_VIEWS: tuple[str, ...] = ("CLASSIC 2D", "SIM 3D")


def _clamp_vol(val: Any, default: float) -> float:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    if f != f:  # NaN
        return default
    return max(0.0, min(1.0, round(f, 2)))


def _coerce_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        s = val.strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off"):
            return False
    return default


def _coerce_choice(val: Any, choices: tuple[str, ...], default: str) -> str:
    if isinstance(val, str):
        up = val.strip().upper()
        if up in choices:
            return up
    return default


@dataclass
class GameSettings:
    """Validated, persistent player preferences across Presentation, Gameplay & Audio."""

    entrances_mode: str = "FULL"      # "FULL", "SHORT", "OFF"
    camera_mode: str = "ARCADE"       # "ARCADE", "WIDE"
    hud_mode: str = "CLASSIC"         # "CLASSIC", "ALL"
    show_hints: bool = True
    effects_enabled: bool = True
    reduced_motion: bool = False
    ai_difficulty: str = "NORMAL"     # "EASY", "NORMAL", "HARD"
    master_volume: float = 0.88
    sfx_volume: float = 1.00
    crowd_volume: float = 0.72
    bgm_volume: float = 0.36
    bgm_enabled: bool = True
    muted: bool = False
    display_mode: str = "WINDOWED"    # "WINDOWED", "BORDERLESS", "FULLSCREEN"
    integer_scale: bool = False
    grapple_loadout_mode: str = "CLASSIC"  # "CLASSIC" (4-tier master) or "SIGNATURE" (24 legend kits)
    instant_replay: bool = True       # RC3: Slow-mo highlight replay on finishers & table crashes
    match_view: str = "CLASSIC 2D"    # "CLASSIC 2D" (arcade sprites) or "SIM 3D" (3D sim style)

    def reset_defaults(self) -> None:
        fresh = GameSettings()
        for k, v in asdict(fresh).items():
            setattr(self, k, v)

    def apply_dict(self, data: dict[str, Any]) -> None:
        if not isinstance(data, dict):
            return
        self.entrances_mode = _coerce_choice(data.get("entrances_mode"), ENTRANCE_MODES, self.entrances_mode)
        self.camera_mode = _coerce_choice(data.get("camera_mode"), CAMERA_MODES, self.camera_mode)
        self.hud_mode = _coerce_choice(data.get("hud_mode"), HUD_MODES, self.hud_mode)
        self.show_hints = _coerce_bool(data.get("show_hints"), self.show_hints)
        self.effects_enabled = _coerce_bool(data.get("effects_enabled"), self.effects_enabled)
        self.reduced_motion = _coerce_bool(data.get("reduced_motion"), self.reduced_motion)
        self.ai_difficulty = _coerce_choice(data.get("ai_difficulty"), AI_DIFF_OPTIONS, self.ai_difficulty)
        self.master_volume = _clamp_vol(data.get("master_volume"), self.master_volume)
        self.sfx_volume = _clamp_vol(data.get("sfx_volume"), self.sfx_volume)
        self.crowd_volume = _clamp_vol(data.get("crowd_volume"), self.crowd_volume)
        self.bgm_volume = _clamp_vol(data.get("bgm_volume"), self.bgm_volume)
        self.bgm_enabled = _coerce_bool(data.get("bgm_enabled"), self.bgm_enabled)
        self.muted = _coerce_bool(data.get("muted"), self.muted)
        self.display_mode = _coerce_choice(data.get("display_mode"), DISPLAY_MODES, self.display_mode)
        self.integer_scale = _coerce_bool(data.get("integer_scale"), self.integer_scale)
        self.grapple_loadout_mode = _coerce_choice(data.get("grapple_loadout_mode"), GRAPPLE_LOADOUT_MODES, self.grapple_loadout_mode)
        self.instant_replay = _coerce_bool(data.get("instant_replay"), self.instant_replay)
        self.match_view = _coerce_choice(data.get("match_view"), MATCH_VIEWS, self.match_view)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["version"] = 1
        return d


class SettingsStore:
    """Loads, validates, syncs, and atomically persists `game_settings.json` with explicit error tracking."""

    def __init__(self, path: str | None = None, bindings=None) -> None:
        self.path: str | None = path
        self.settings = GameSettings()
        self.last_error: str = ""
        # Seed defaults from controls.json bindings if present before loading game_settings.json
        if bindings is not None:
            self.settings.reduced_motion = bool(getattr(bindings, "reduced_motion", False))
            self.settings.effects_enabled = bool(getattr(bindings, "effects_enabled", True))
            self.settings.ai_difficulty = _coerce_choice(
                getattr(bindings, "ai_difficulty", "NORMAL"), AI_DIFF_OPTIONS, "NORMAL"
            )
        if self.path:
            self.load()

    def load(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target or not os.path.exists(target):
            self.last_error = ""
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                self.last_error = "Settings file invalid (using defaults)"
                return False
            self.settings.apply_dict(raw)
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = f"Settings load error (using defaults): {type(exc).__name__}"
            return False

    def save(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target:
            self.last_error = "No settings save path configured"
            return False
        tmp_path = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self.settings.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target)
            self.last_error = ""
            return True
        except OSError as exc:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            self.last_error = f"Could not save settings: {exc.strerror or type(exc).__name__}"
            return False

    def apply_to_runtime(self, sim=None, sfx=None, presenter=None, *, preserve_ai_difficulty: bool = False) -> None:
        """Apply all current settings immediately to MatchSimulation, SoundBank, and DisplayPresenter."""
        s = self.settings
        if sim is not None:
            sim.camera_mode = s.camera_mode
            sim.hud_mode = s.hud_mode
            sim.show_hints = s.show_hints
            sim.effects_enabled = s.effects_enabled
            sim.reduced_motion = s.reduced_motion
            if hasattr(sim, "crowd_fx"):
                sim.crowd_fx.reduced_motion = s.reduced_motion
            if not preserve_ai_difficulty:
                sim.ai_difficulty = s.ai_difficulty
            sim.grapple_loadout_mode = s.grapple_loadout_mode
            sim.instant_replay_enabled = s.instant_replay
            if hasattr(sim, "match"):
                if not preserve_ai_difficulty:
                    sim.match.ai_difficulty = s.ai_difficulty
                sim.match.grapple_loadout_mode = s.grapple_loadout_mode
        if presenter is not None:
            presenter.apply_settings(s)
        if sfx is not None:
            sfx.master_volume = s.master_volume
            sfx.sfx_volume = s.sfx_volume
            sfx.crowd_volume = s.crowd_volume
            sfx.bgm_volume = s.bgm_volume
            was_muted = bool(sfx.muted)
            was_bgm = bool(sfx.bgm_enabled)
            sfx.muted = s.muted
            sfx.bgm_enabled = s.bgm_enabled
            if sfx.enabled:
                if s.muted and not was_muted:
                    try:
                        import pygame
                        pygame.mixer.stop()
                    except Exception:
                        pass
                    if hasattr(sfx, "stop_bgm"):
                        sfx.stop_bgm()
                    else:
                        sfx._current_bgm_key = ""
                elif (not s.muted) and was_muted:
                    cur = sfx.mode
                    sfx.mode = "idle"
                    sfx.set_mode(cur)
                if (not s.bgm_enabled) and was_bgm:
                    if hasattr(sfx, "stop_bgm"):
                        sfx.stop_bgm()
                    else:
                        if sfx._bgm_ch is not None:
                            sfx._bgm_ch.stop()
                        sfx._current_bgm_key = ""
                elif s.bgm_enabled and (not was_bgm) and not s.muted:
                    sfx._sync_bgm_for_mode(force=True)
                sfx._apply_bus_volumes()

    def sync_from_runtime(self, sim=None, sfx=None, save: bool = True) -> None:
        """Mirror hot-key changes (F5..F11, H, -/=) back into GameSettings and optionally persist."""
        s = self.settings
        if sim is not None:
            s.camera_mode = _coerce_choice(sim.camera_mode, CAMERA_MODES, s.camera_mode)
            s.hud_mode = _coerce_choice(sim.hud_mode, HUD_MODES, s.hud_mode)
            s.show_hints = bool(sim.show_hints)
            s.effects_enabled = bool(sim.effects_enabled)
            s.reduced_motion = bool(sim.reduced_motion)
            s.ai_difficulty = _coerce_choice(sim.ai_difficulty, AI_DIFF_OPTIONS, s.ai_difficulty)
            if hasattr(sim, "grapple_loadout_mode"):
                s.grapple_loadout_mode = _coerce_choice(sim.grapple_loadout_mode, GRAPPLE_LOADOUT_MODES, s.grapple_loadout_mode)
        if sfx is not None:
            s.master_volume = _clamp_vol(sfx.master_volume, s.master_volume)
            s.sfx_volume = _clamp_vol(sfx.sfx_volume, s.sfx_volume)
            s.crowd_volume = _clamp_vol(sfx.crowd_volume, s.crowd_volume)
            s.bgm_volume = _clamp_vol(sfx.bgm_volume, s.bgm_volume)
            s.bgm_enabled = bool(sfx.bgm_enabled)
            s.muted = bool(sfx.muted)
        if save and self.path:
            self.save()
