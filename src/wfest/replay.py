"""Deterministic input replay & state hashing for WWF WrestleFest."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from .ai import compute_ai_input
from .combat import InputState, MatchState
from .rumble import create_rumble_match, step_rumble
from .tag import create_tag_match, step_tag


def match_state_hash(match: MatchState) -> str:
    """Compute a deterministic SHA-256 digest of the full match simulation state."""
    parts = [
        f"m={match.mode}",
        f"t={match.tick}",
        f"rem={match.time_remaining_ticks}",
        f"over={int(match.match_over)}",
        f"pin={match.active_pin}:{match.pin_count}",
    ]
    for w in match.wrestlers:
        parts.append(
            f"w{w.uid}:{w.spec.key}:{w.x:.2f},{w.y:.2f},{w.z:.2f}:"
            f"{w.hp}:{w.action}:{w.action_ticks}:{int(w.eliminated)}:{int(w.legal)}"
        )
    parts.append(f"ref:{match.referee.x:.2f},{match.referee.y:.2f}:{match.referee.action}")
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


@dataclass
class ReplayScript:
    mode: str
    seed: int
    picks: list[str]
    frames: list[dict[int, InputState]] = field(default_factory=list)

    def run(self) -> tuple[MatchState, str]:
        if self.mode == "tag":
            match = create_tag_match(team_a=self.picks, seed=self.seed)
            step_fn = step_tag
        else:
            match = create_rumble_match(player_picks=self.picks, seed=self.seed)
            step_fn = step_rumble

        for human_inputs in self.frames:
            all_inputs: dict[int, InputState] = {}
            for w in match.wrestlers:
                if w.is_human and w.uid in human_inputs:
                    all_inputs[w.uid] = human_inputs[w.uid]
                elif not w.is_human:
                    all_inputs[w.uid] = compute_ai_input(match, w)
                else:
                    all_inputs[w.uid] = InputState()
            step_fn(match, all_inputs)
        return match, match_state_hash(match)
