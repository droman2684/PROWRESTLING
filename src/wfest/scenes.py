"""5-stage arcade scene state machine for WWF WrestleFest."""
from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from .ai import compute_ai_input
from .combat import InputState, MatchState
from .reference import PLAYABLE_ROSTER
from .render import ArcadeRenderer
from .rom_assets import AssetBank
from .rumble import create_rumble_match, step_rumble
from .tag import create_tag_match, step_tag


@dataclass
class SceneController:
    assets: AssetBank
    renderer: ArcadeRenderer
    stage: str = "title"  # title | game_select | player_select | entrance | match
    tick: int = 0
    credits: int = 1
    mode_cursor: int = 0  # 0=rumble, 1=tag
    select_cursor: int = 0
    picks: list[str] = field(default_factory=list)
    match: MatchState | None = None
    _prev_btn1: bool = False
    _prev_btn2: bool = False
    _prev_start: bool = False
    _prev_dx: int = 0
    _prev_dy: int = 0

    def read_keyboard(self) -> InputState:
        keys = pygame.key.get_pressed()
        dx = (1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0) - (
            1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0
        )
        dy = (1 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0) - (
            1 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0
        )
        btn1 = bool(keys[pygame.K_z] or keys[pygame.K_j] or keys[pygame.K_SPACE])
        btn2 = bool(keys[pygame.K_x] or keys[pygame.K_k] or keys[pygame.K_LSHIFT])
        start = bool(keys[pygame.K_RETURN] or keys[pygame.K_1])
        coin = bool(keys[pygame.K_5] or keys[pygame.K_c])

        inp = InputState(
            dx=dx,
            dy=dy,
            btn1=btn1,
            btn2=btn2,
            start=start,
            coin=coin,
            btn1_pressed=btn1 and not self._prev_btn1,
            btn2_pressed=btn2 and not self._prev_btn2,
            start_pressed=start and not self._prev_start,
        )
        self._prev_btn1 = btn1
        self._prev_btn2 = btn2
        self._prev_start = start
        return inp

    def step(self, inp: InputState) -> list:
        self.tick += 1
        dx_edge = inp.dx if inp.dx != self._prev_dx else 0
        dy_edge = inp.dy if inp.dy != self._prev_dy else 0
        self._prev_dx = inp.dx
        self._prev_dy = inp.dy

        if inp.coin:
            self.credits = min(9, self.credits + 1)

        if self.stage == "title":
            if inp.start_pressed or inp.btn1_pressed:
                self.stage = "game_select"
                self.tick = 0
            return []

        if self.stage == "game_select":
            if dx_edge != 0:
                self.mode_cursor = (self.mode_cursor + dx_edge) % 2
            if inp.start_pressed or inp.btn1_pressed:
                self.picks.clear()
                self.select_cursor = 0
                self.stage = "player_select"
                self.tick = 0
            return []

        if self.stage == "player_select":
            n = len(PLAYABLE_ROSTER)
            if dx_edge != 0:
                self.select_cursor = (self.select_cursor + dx_edge) % n
            if dy_edge != 0:
                self.select_cursor = (self.select_cursor + dy_edge * 5) % n
            if inp.btn2_pressed:
                if self.picks:
                    self.picks.pop()
                else:
                    self.stage = "game_select"
            elif inp.btn1_pressed or inp.start_pressed:
                key = PLAYABLE_ROSTER[self.select_cursor].key
                if key not in self.picks:
                    self.picks.append(key)
                need = 2 if self.mode_cursor == 1 else 1
                if len(self.picks) >= need:
                    self.stage = "entrance"
                    self.tick = 0
            return []

        if self.stage == "entrance":
            if self.tick >= 135 or inp.start_pressed or inp.btn1_pressed:
                if self.mode_cursor == 1:
                    self.match = create_tag_match(team_a=self.picks, seed=1991 + self.tick)
                else:
                    self.match = create_rumble_match(player_picks=self.picks, seed=1991 + self.tick)
                self.match.credits = self.credits
                self.stage = "match"
                self.tick = 0
            return []

        if self.stage == "match" and self.match is not None:
            if self.match.match_over and (inp.start_pressed or inp.btn1_pressed):
                self.stage = "title"
                self.match = None
                self.tick = 0
                return []
            all_inputs: dict[int, InputState] = {}
            for w in self.match.wrestlers:
                if w.is_human and w.slot_idx == 0:
                    all_inputs[w.uid] = inp
                elif not w.is_human:
                    all_inputs[w.uid] = compute_ai_input(self.match, w)
                else:
                    all_inputs[w.uid] = InputState()
            if self.match.mode == "tag":
                step_tag(self.match, all_inputs)
            else:
                step_rumble(self.match, all_inputs)
            return list(self.match.events)

        return []

    def render(self) -> pygame.Surface:
        if self.stage == "title":
            return self.renderer.render_title(self.tick, self.credits)
        if self.stage == "game_select":
            return self.renderer.render_game_select(self.mode_cursor, self.tick, self.credits)
        if self.stage == "player_select":
            mode = "tag" if self.mode_cursor == 1 else "rumble"
            return self.renderer.render_player_select(mode, self.select_cursor, self.picks, self.tick)
        if self.stage == "entrance":
            return self.renderer.render_entrance(self.picks, self.tick)
        if self.stage == "match" and self.match is not None:
            return self.renderer.render_match(self.match)
        return self.renderer.render_title(self.tick, self.credits)
