"""AAA-7: Clean typed application state & broadcast preferences container for Empire Pro Wrestling 3D."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AppSessionState:
    """Centralized, serializable runtime state replacing scattered local variables."""
    screen: str = "main"
    match_mode: str = "singles"
    control_mode: str = "1P_CPU"
    rumble_size: int = 20
    zoom_preset: str = "CLOSE"
    commentary_enabled: bool = True
    replay_enabled: bool = True
    paused: bool = False
    fed_tab: int = 0
    fed_slot_cursor: int = 0
    toast_text: str = ""
    toast_until: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def show_toast(self, msg: str, now: float, duration_s: float = 2.4) -> None:
        self.toast_text = str(msg or "")
        self.toast_until = float(now) + float(duration_s)
