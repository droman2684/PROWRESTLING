"""Decoupled tick-stamped audio dispatcher for WWF WrestleFest."""
from __future__ import annotations

import json
from pathlib import Path

import pygame

from .combat import SemanticEvent
from .reference import ROOT_DIR

AUDIO_DIR = ROOT_DIR / "assets" / "audio_wrestlefest"

EVENT_TO_WAV = {
    "hit": "wf_punch",
    "slam": "wf_slam_heavy",
    "rope_bounce": "wf_rope_bounce",
    "crowd_pop": "wf_crowd_roar",
    "bell": "wf_bell",
    "eliminated": "wf_ann_top_rope",
    "entry": "wf_ui_start_sting",
    "pin_win": "wf_bell",
}

STAGE_BGM = {
    "title": "wf_bgm_title",
    "game_select": "wf_bgm_menu",
    "player_select": "wf_bgm_menu",
    "entrance": "wf_bgm_intro",
    "match_rumble": "wf_bgm_rumble",
    "match_tag": "wf_bgm_match",
    "victory": "wf_bgm_victory",
}


class ArcadeAudio:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled and pygame.mixer.get_init() is not None
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.last_played_tick: dict[str, int] = {}
        self.current_bgm: str | None = None
        if self.enabled:
            self._load_pack()

    def _load_pack(self) -> None:
        pack_path = AUDIO_DIR / "audio_pack.json"
        if not pack_path.is_file():
            return
        try:
            data = json.loads(pack_path.read_text(encoding="utf-8"))
        except Exception:
            return
        for key, meta in data.get("assets", {}).items():
            if key.startswith("wf_bgm_"):
                continue
            wav_p = AUDIO_DIR / meta.get("relative_path", f"{key}.wav")
            if wav_p.is_file():
                try:
                    self.sounds[key] = pygame.mixer.Sound(str(wav_p))
                except Exception:
                    pass

    def play_event(self, ev: SemanticEvent) -> bool:
        """Play a semantic event if not deduplicated on the same/recent tick."""
        wav_key = EVENT_TO_WAV.get(ev.kind)
        if ev.kind == "count":
            n = int(ev.intensity)
            wav_key = {1: "wf_ref_one", 2: "wf_ref_two", 3: "wf_ref_three"}.get(n)
        if not wav_key:
            return False
        prev = self.last_played_tick.get(wav_key, -999)
        if ev.tick - prev < 4:
            return False
        self.last_played_tick[wav_key] = ev.tick
        if self.enabled and wav_key in self.sounds:
            self.sounds[wav_key].play()
        return True

    def sync_bgm(self, stage_key: str) -> None:
        bgm_key = STAGE_BGM.get(stage_key)
        if not bgm_key or bgm_key == self.current_bgm:
            return
        self.current_bgm = bgm_key
        if not self.enabled:
            return
        wav_p = AUDIO_DIR / f"{bgm_key}.wav"
        if wav_p.is_file():
            try:
                pygame.mixer.music.load(str(wav_p))
                pygame.mixer.music.set_volume(0.45)
                pygame.mixer.music.play(-1)
            except Exception:
                pass

    def stop_bgm(self) -> None:
        self.current_bgm = None
        if self.enabled:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
