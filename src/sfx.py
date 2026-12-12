"""44.1 kHz Stereo Arcade Pro-Wrestling Audio Engine with Default WWF WrestleFest Recovered Audio Pack.

Features:
  - Default WWF WrestleFest (1991) recovered OKI MSM6295 ADPCM impacts, brass bell, referee counts
    ("ONE!", "TWO!", "THREE!"), ring announcer & play-by-play move calls, crowd roar/boo, and
    seamless YM2151 arcade BGM loops (`assets/audio_wrestlefest/audio_pack.json`) — zero MAME/ROM
    dependency at runtime.
  - Graceful automatic fallback to 132 disk-cached procedural WAVs (`assets/cache_audio/v1/`) for
    all target-only events absent in WrestleFest (whiff, chair, cage, ladder, table, ambient crowd
    beds, Rumble buzzer, etc.) or if any pack asset is missing/corrupt.
  - Dedicated hardware-inspired mixer buses (32 channels: 8 reserved + 24 dynamic priority voices):
      CH 0: Ambient Crowd Low | CH 1: Ambient Crowd Surge | CH 2: Seamless BGM | CH 3: Brass Bell
      CH 4: Referee Voice (Prio 8) | CH 5: Announcer / Move Calls (Prio 11) | CH 6: Crowd React (Prio 6) | CH 7: Commentary booth + ring announcer (WRC9)
  - Semantic event interface `emit_audio(event_id, sim_tick, actor_id, context)` with stable
    `event_instance_id` deduplication, deterministic simulation-tick cooldowns, headroom anti-clip
    scaling, pause/resume safety, and structured debug telemetry.
"""

from __future__ import annotations

from collections import deque
import math
import os
import random
import time
from typing import Any
import pygame

from audio_dsp import AUDIO_CACHE_VERSION, SAMPLE_RATE, build_audio_manifest, write_stereo_wav
from audio_pack import AudioPackLoadResult, load_audio_pack

WORLD_W = 1280.0

# Dedicated reserved channels mirroring WrestleFest Z80 priority tiers so BGM, Crowd, Bell,
# Referee Counts, Announcer Calls & Crowd Reactions NEVER get stolen in 6-man brawls!
CH_CROWD_LOW = 0
CH_CROWD_ROAR = 1
CH_BGM = 2
CH_BELL = 3
CH_VOICE_REF = 4
CH_VOICE_ANN = 5
CH_CROWD_REACT = 6
CH_VOICE_COMM = 7       # WRC9.1: the voiced commentary booth
RESERVED_CHANNELS = 8
TOTAL_CHANNELS = 32

# Multi-variant fallback groups -> maps logical cue name to tuple of procedural cached wav stems
VARIANT_GROUPS: dict[str, tuple[str, ...]] = {
    "whiff": ("whiff_0", "whiff_1", "whiff_2"),
    "dive_whoosh": ("dive_whoosh_0", "dive_whoosh_1"),
    "punch_1": ("punch_1_0", "punch_1_1", "punch_1_2"),
    "punch_2": ("punch_2_0", "punch_2_1", "punch_2_2"),
    "punch_3": ("punch_3_0", "punch_3_1", "punch_3_2"),
    "punch": ("punch_2_0", "punch_2_1", "punch_2_2"),
    "chop": ("chop_0", "chop_1", "chop_2"),
    "slap": ("slap_0", "slap_1", "slap_2"),
    "club": ("club_0", "club_1", "club_2"),
    "body_hit": ("body_hit_0", "body_hit_1", "body_hit_2"),
    "kick": ("kick_0", "kick_1", "kick_2"),
    "superkick": ("superkick_0", "superkick_1"),
    "impact_grunt": ("grunt_0", "grunt_1", "grunt_2"),
    "impact_grunt_heavy": ("grunt_heavy_0", "grunt_heavy_1"),
    "guard_block": ("guard_block_0", "guard_block_1", "guard_block_2"),
    "shoulder_bump": ("shoulder_bump_0", "shoulder_bump_1"),
    "mat": ("mat_0", "mat_1", "mat_2"),
    "slam": ("slam_0", "slam_1", "slam_2"),
    "slam_heavy": ("slam_heavy_0", "slam_heavy_1", "slam_heavy_2"),
    "slam_finisher": ("slam_finisher_0", "slam_finisher_1"),
    "body_thud_light": ("body_thud_light_0", "body_thud_light_1"),     # WRC10.2
    "body_thud_heavy": ("body_thud_heavy_0", "body_thud_heavy_1"),
    "body_thud_super": ("body_thud_super_0", "body_thud_super_1"),
    "ring_rattle": ("ring_rattle_0", "ring_rattle_1"),
    "bounce": ("bounce_0", "bounce_1", "bounce_2"),
    "stomp": ("stomp_0", "stomp_1", "stomp_2"),
    "stomp_mat": ("stomp_mat_0", "stomp_mat_1", "stomp_mat_2"),
    "step_run": ("step_run_0", "step_run_1", "step_run_2"),
    "rope": ("rope_0", "rope_1", "rope_2"),
    "corner_crash": ("corner_crash_0", "corner_crash_1"),
    "lockup": ("lockup_0", "lockup_1", "lockup_2"),
    "grab": ("grab_0", "grab_1"),
    "lift": ("lift_0", "lift_1"),
    "table_break": ("table_break_0", "table_break_1"),
    "chair": ("chair_0", "chair_1"),
    "cage_clang": ("cage_clang_0", "cage_clang_1", "cage_clang_2"),
    "cage_hit": ("cage_clang_0", "cage_clang_1", "cage_clang_2"),
    "cage_climb": ("cage_climb_0", "cage_climb_1", "cage_climb_2"),
    "ladder_climb": ("ladder_climb_0", "ladder_climb_1", "ladder_climb_2"),
    "ladder_bash": ("ladder_bash_0", "ladder_bash_1"),
    "ladder_crash": ("ladder_crash_0", "ladder_crash_1"),
    "belt_chain": ("belt_chain_0", "belt_chain_1", "belt_chain_2"),
    "parry": ("parry_0", "parry_1"),
    "kickout": ("kickout_0", "kickout_1"),
    "count": ("count_1", "count_2", "count_3"),
    "ref_count": ("count_1", "count_2", "count_3"),
    "mash": ("mash_0", "mash_1", "mash_2", "mash_3"),
    "crowd_pop": ("crowd_pop_med",),
}

# Semantic event IDs -> logical cue aliases (A10/A12 semantic audio event contract)
# S2 variety on the impact bus: each play picks a take (as recorded / -6 % / +6 % pitch, made by
# resampling - a factor over 1 plays faster and higher) and a level within this range
VARY_IMPACTS = True
VARY_PITCH = (0.94, 1.06)
VARY_GAIN = (0.86, 1.04)

SEMANTIC_EVENT_TO_CUE: dict[str, str] = {
    "combat.strike.punch_light": "punch_1",
    "combat.strike.punch_med": "punch_2",
    "combat.strike.heavy_or_kick": "kick",
    "combat.strike.chop": "chop",
    "combat.slam.bodyslam": "slam",
    "combat.slam.heavy_and_finisher": "slam_heavy",
    "combat.mat.landing_and_bounce": "mat",
    "combat.ring.rope_bounce": "rope",
    "combat.ring.corner_crash": "corner_crash",
    "loco.run_step": "step_run",
    "match.bell.ring": "bell",
    "referee.pin.count_1": "count_1",
    "referee.pin.count_2": "count_2",
    "referee.pin.count_3": "count_3",
    "announcer.nearfall_two_count": "kickout",
    "announcer.tag_corner": "hot_tag",
    "announcer.match_intro_one_fall": "announcer_one_fall",
    "announcer.top_rope": "announcer_top_rope",
    "announcer.good_teamwork": "announcer_teamwork",
    "announcer.congrats": "announcer_congrats",
    "announcer.king_rumble": "announcer_king_rumble",
    "voice.finisher_shout": "finisher",
    "crowd.roar_pop": "crowd_pop",
    "crowd.boo": "crowd_boo",
    "ui.confirm": "ui_confirm",
    "ui.start_match_sting": "ui_start_match",
}

# Verified play-by-play move name -> WrestleFest OKI announcer call cue (A06 listening verified)
MOVE_NAME_TO_CALL_CUE: dict[str, str] = {
    "BODY SLAM": "call_body_slam",
    "BACKBREAKER": "call_backbreaker",
    "DDT": "call_ddt",
    "SNAKE DDT": "call_ddt",
    "PILEDRIVER": "call_piledriver",
    "TOMBSTONE PILEDRIVER": "call_piledriver",
    "VERTICAL SUPLEX": "call_suplex",
    "SUPLEX": "call_suplex",
    "BACK DROP": "call_suplex",
    "ATOMIC DROP": "call_atomic_drop",
    "CLOTHESLINE": "call_clothesline",
    "POWER SLAM": "call_power_slam",
    "POWERSLAM": "call_power_slam",
    "POWERBOMB": "call_power_slam",
    "SPINEBUSTER": "call_power_slam",
    "RAZOR'S EDGE": "call_power_slam",
    "F5": "call_power_slam",
    "SLEEPER HOLD": "call_sleeper",
    "FIGURE-FOUR": "call_figure_four",
    "FIGURE-FOUR LEGLOCK": "call_figure_four",
    "FIGURE FOUR LEGLOCK": "call_figure_four",
    "PERFECT-PLEX": "call_perfect_plex",
    "GORILLA PRESS": "call_gorilla_press",
    "GORILLA PRESS SLAM": "call_gorilla_press",
    "MILLION DOLLAR DREAM": "call_md_dream",
    "ATOMIC LEG DROP": "call_leg_drop",
    "MACHO ELBOW DROP": "call_elbow_drop",
    "BIG BOOT": "call_big_boot",
}

# Verified Howard Finkel ring entrance intros for legends in both WrestleFest & our roster
ROSTER_INTRO_CUES: dict[str, str] = {
    "hogan": "intro_hogan",
    "warrior": "intro_warrior",
    "jake": "intro_jake",
    "perfect": "intro_perfect",
    "dibiase": "intro_dibiase",
}

# Calibrated mix gains with clean headroom (eliminates the A01 1.47x clipping while keeping impacts punchy!)
CUE_GAINS: dict[str, float] = {
    "body_thud_light": 0.40, "body_thud_heavy": 0.46, "body_thud_super": 0.52, "ring_rattle": 0.42,
    "whiff": 0.38,
    "dive_whoosh": 0.56,
    "punch_1": 0.68,
    "punch_2": 0.74,
    "punch_3": 0.80,
    "punch": 0.74,
    "chop": 0.80,
    "kick": 0.80,
    "superkick": 0.84,
    "impact_grunt": 0.36,
    "impact_grunt_heavy": 0.42,
    "guard_block": 0.62,
    "shoulder_bump": 0.68,
    "mat": 0.68,
    "slam": 0.80,
    "slam_heavy": 0.84,
    "slam_finisher": 0.86,
    "bounce": 0.50,
    "stomp": 0.72,
    "stomp_mat": 0.74,
    "step_run": 0.30,
    "rope": 0.64,
    "corner_crash": 0.78,
    "lockup": 0.64,
    "grab": 0.42,
    "lift": 0.48,
    "mash": 0.42,
    "tier_up": 0.48,
    "table_break": 0.86,
    "chair_pickup": 0.56,
    "chair": 0.84,
    "cage_clang": 0.82,
    "cage_climb": 0.48,
    "ladder_pickup": 0.60,
    "ladder_setup": 0.70,
    "ladder_climb": 0.48,
    "ladder_bash": 0.82,
    "ladder_crash": 0.80,
    "belt_chain": 0.54,
    "count": 0.82,
    "count_1": 0.80,
    "count_2": 0.84,
    "count_3": 0.86,
    "ringout_tick": 0.38,
    "ringout_urgent": 0.50,
    "ref_whistle": 0.72,
    "ref_bump": 0.78,
    "bell": 0.80,
    "bell_hi": 0.76,
    "buzzer": 0.80,
    "rumble_tick": 0.52,
    "rumble_tick_final": 0.68,
    "parry": 0.72,
    "kickout": 0.74,
    "finisher": 0.80,
    "finisher_ready": 0.58,
    "dizzy": 0.52,
    "tag_slap": 0.74,
    "hot_tag": 0.78,
    "partner_save": 0.66,
    "miss": 0.60,
    "ui_move": 0.42,
    "ui_confirm": 0.52,
    "ui_cancel": 0.48,
    "ui_start_match": 0.68,
    "crowd_pop": 0.56,
    "crowd_pop_light": 0.30,
    "crowd_pop_med": 0.42,
    "crowd_pop_big": 0.52,
    "crowd_ooh": 0.46,
    "crowd_boo": 0.48,
}

# Minimum cooldown (seconds / 60Hz ticks equivalent) to eliminate phase-stacking in crowded brawls
CUE_COOLDOWNS: dict[str, float] = {
    "whiff": 0.045,
    "punch_1": 0.035,
    "punch_2": 0.035,
    "punch_3": 0.045,
    "punch": 0.035,
    "chop": 0.045,
    "kick": 0.045,
    "impact_grunt": 0.085,
    "impact_grunt_heavy": 0.100,
    "slam": 0.055,
    "slam_heavy": 0.060,
    "mat": 0.050,
    "rope": 0.070,
    "lockup": 0.060,
    "mash": 0.120,                       # two men pushing: a grunt, not a drum roll
    "step_run": 0.110,
    "belt_chain": 0.140,
    "crowd_pop": 0.340,
    "crowd_pop_light": 0.300,
    "crowd_pop_med": 0.360,
    "crowd_pop_big": 0.440,
    "crowd_ooh": 0.380,
    "crowd_boo": 0.450,
}

# Global / centered cues that should NOT be narrowed by individual actor world X
CENTERED_CUES = frozenset({
    "crowd_pop", "crowd_pop_light", "crowd_pop_med", "crowd_pop_big",
    "crowd_ooh", "crowd_boo", "bell", "bell_hi", "buzzer",
    "rumble_tick", "rumble_tick_final", "ringout_tick", "ringout_urgent",
    "finisher", "finisher_ready", "ui_move", "ui_confirm", "ui_cancel", "ui_start_match",
    "count_1", "count_2", "count_3", "kickout", "hot_tag",
    "announcer_one_fall", "announcer_top_rope", "announcer_teamwork",
    "announcer_congrats", "announcer_king_rumble",
})

# Headroom scaling keeps simultaneous multi-layer mixes cleanly under 1.0 FS (matching WrestleFest's 0-clip mix)
SFX_HEADROOM_SCALE = 0.78

# WRC10.2: a landing is layered by the move's weight (the cue) and the body's (impact_weight, a
# one-shot hint the rules set before they play the landing; "heavy" when nobody set it)
IMPACT_LAYERS: dict[str, tuple[tuple[str, float], ...]] = {
    "mat": (),
    "slam": (("body_thud_{w}", 0.55),),
    "slam_heavy": (("body_thud_{w}", 0.75), ("ring_rattle", 0.45)),
    "slam_finisher": (("body_thud_{w}", 0.95), ("ring_rattle", 0.70), ("bounce", 0.55)),
    "corner_crash": (("ring_rattle", 0.60),),
    "table_break": (("body_thud_{w}", 0.70),),
}
WEIGHT_LAYER = {"cruiser": ("light", 0.72), "light": ("light", 0.80), "heavy": ("heavy", 1.0),
                "super_heavy": ("super", 1.22)}


class SoundBank:
    """44.1 kHz Stereo Arcade Wrestling Audio Controller with Default WWF WrestleFest Audio Pack."""

    def __init__(
        self,
        cache_dir: str | None = None,
        bgm_enabled: bool = True,
        bgm_path: str | None = None,
        pack_dir: str | None = None,
        use_wrestlefest_pack: bool = True,
    ) -> None:
        self.enabled = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._pitch_cache: dict[str, list] = {}
        self.pack_sounds: dict[str, pygame.mixer.Sound] = {}
        self.pack_overrides: dict[str, dict[str, Any]] = {}
        self.pack_result: AudioPackLoadResult = AudioPackLoadResult()
        self.pack_diagnostics: list[str] = []
        self.use_wrestlefest_pack: bool = use_wrestlefest_pack

        self._last_play_t: dict[str, float] = {}
        self._last_play_tick: dict[str, int] = {}
        self._last_var_idx: dict[str, int] = {}
        self._scheduled: list[tuple[float, str, float | None, float, bool]] = []
        self._seen_instance_ids: set[str] = set()
        self._seen_instance_order: deque[str] = deque()
        self._max_seen_instances: int = 256
        self._channel_priorities: dict[int, int] = {}
        self.telemetry_log: deque[dict[str, Any]] = deque(maxlen=512)
        self.sim_tick: int | None = None
        self.paused: bool = False

        # Bus volumes (preserving all existing SettingsStore attributes + adding voice/ui buses)
        self.master_volume: float = 0.88
        self.sfx_volume: float = 1.00
        self.voice_volume: float = 1.00
        self.ui_volume: float = 1.00
        self.crowd_volume: float = 0.72
        self.bgm_volume: float = 0.38
        self.muted: bool = False
        self.bgm_enabled: bool = bgm_enabled

        self.mode: str = "idle"  # "idle", "intro", "select", "match", "victory"
        self._match_bgm_variant: str = "bgm_match"  # "bgm_match", "bgm_danger", "bgm_rumble"
        self._crowd_low_ch: pygame.mixer.Channel | None = None
        self._crowd_roar_ch: pygame.mixer.Channel | None = None
        self._bgm_ch: pygame.mixer.Channel | None = None
        self._bell_ch: pygame.mixer.Channel | None = None
        self._voice_ref_ch: pygame.mixer.Channel | None = None
        self._voice_ann_ch: pygame.mixer.Channel | None = None
        self._crowd_react_ch: pygame.mixer.Channel | None = None
        self._all_channels: tuple[pygame.mixer.Channel, ...] = ()
        self._dyn_rr_cursor: int = RESERVED_CHANNELS
        self._telemetry_poll_voices: bool = False
        self._crowd_smooth: float = 0.0
        self._bgm_duck: float = 1.0
        self._current_bgm_key: str = ""
        self.custom_bgm_path: str | None = None
        self._music_loaded: bool = False
        self.impact_weight: str = "heavy"        # WRC10.2: one-shot weight hint for the next landing
        self.commentary_volume: float = 1.0      # WRC10.4: the booth (voice_bank)

        # Subtle HUD feedback toast when toggling mute / BGM / volume
        self.toast_text: str = ""
        self.toast_timer: float = 0.0

        try:
            from app_paths import get_resource_root, get_user_data_dir, is_frozen_bundle
            root_dir = get_resource_root()
            user_cache_root = get_user_data_dir() if is_frozen_bundle() else root_dir
        except Exception:
            root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            user_cache_root = root_dir
        if cache_dir is None:
            cache_dir = os.path.join(user_cache_root, "assets", "cache_audio", f"v{AUDIO_CACHE_VERSION}")
        self.cache_dir = cache_dir
        self.pack_dir = pack_dir if pack_dir is not None else os.path.join(root_dir, "assets", "audio_wrestlefest")
        # Only stream external custom MP3 if caller explicitly supplies bgm_path;
        # by default, recovered WrestleFest YM2151 tracks lead as the game's default BGM!
        self.custom_bgm_path = bgm_path if (bgm_path and os.path.isfile(bgm_path)) else None

        try:
            cur_init = pygame.mixer.get_init()
            if cur_init is not None and (cur_init[0] != SAMPLE_RATE or cur_init[2] != 2):
                pygame.mixer.quit()
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(TOTAL_CHANNELS)
            pygame.mixer.set_reserved(RESERVED_CHANNELS)

            self._all_channels = tuple(pygame.mixer.Channel(i) for i in range(TOTAL_CHANNELS))
            self._crowd_low_ch = self._all_channels[CH_CROWD_LOW]
            self._crowd_roar_ch = self._all_channels[CH_CROWD_ROAR]
            self._bgm_ch = self._all_channels[CH_BGM]
            self._bell_ch = self._all_channels[CH_BELL]
            self._voice_ref_ch = self._all_channels[CH_VOICE_REF]
            self._voice_ann_ch = self._all_channels[CH_VOICE_ANN]
            self._crowd_react_ch = self._all_channels[CH_CROWD_REACT]

            self._load_or_build_bank()
            if self.use_wrestlefest_pack:
                self._load_wrestlefest_pack()
            self._load_custom_bgm()
            self.enabled = True
        except Exception as exc:
            self.pack_diagnostics.append(f"mixer_init_failed: {type(exc).__name__}")
            self.enabled = False

    def _load_wrestlefest_pack(self) -> None:
        """Load validated recovered WrestleFest WAV pack; gracefully degrade on any missing/corrupt file."""
        self.pack_result = load_audio_pack(self.pack_dir)
        self.pack_diagnostics.extend(self.pack_result.diagnostics)
        if not self.pack_result.loaded:
            return
        loaded_assets: dict[str, pygame.mixer.Sound] = {}
        for asset_id, abs_wav in self.pack_result.valid_asset_paths.items():
            try:
                snd = pygame.mixer.Sound(abs_wav)
                loaded_assets[asset_id] = snd
                self.sounds[asset_id] = snd
            except Exception as exc:
                self.pack_diagnostics.append(f"audio_pack_corrupt_wav: {asset_id} ({type(exc).__name__})")
        self.pack_sounds = loaded_assets
        self.pack_overrides = {
            cue: spec
            for cue, spec in self.pack_result.cue_overrides.items()
            if spec.get("asset") in loaded_assets
        }

    def _load_custom_bgm(self) -> None:
        self._music_loaded = False
        if not self.custom_bgm_path or not os.path.isfile(self.custom_bgm_path):
            return
        try:
            pygame.mixer.music.load(self.custom_bgm_path)
            self._music_loaded = True
        except Exception:
            self._music_loaded = False

    def stop_bgm(self, fade_ms: int = 0) -> None:
        """Stop active background music across both streamed track and BGM channel."""
        if self._music_loaded:
            try:
                if fade_ms > 0 and pygame.mixer.music.get_busy():
                    pygame.mixer.music.fadeout(fade_ms)
                else:
                    pygame.mixer.music.stop()
            except Exception:
                pass
        if self._bgm_ch is not None:
            if fade_ms > 0 and self._bgm_ch.get_busy():
                self._bgm_ch.fadeout(fade_ms)
            else:
                self._bgm_ch.stop()
        self._current_bgm_key = ""

    def _pitched(self, stem: str, snd):
        """One of three takes of a body sound: as recorded, a little lower, a little higher
        (resampled once, on first use, and kept). Long sounds are left alone."""
        takes = self._pitch_cache.get(stem)
        if takes is None:
            takes = [snd]
            try:
                import numpy as np
                arr = pygame.sndarray.array(snd)
                if 0 < arr.shape[0] <= int(SAMPLE_RATE * 1.6):
                    for f in VARY_PITCH:
                        idx = np.arange(0.0, arr.shape[0] - 1, f).astype(np.int64)
                        takes.append(pygame.sndarray.make_sound(np.ascontiguousarray(arr[idx])))
            except Exception:
                takes = [snd]
            self._pitch_cache[stem] = takes
        return random.choice(takes)

    def _load_or_build_bank(self) -> None:
        manifest = build_audio_manifest()
        os.makedirs(self.cache_dir, exist_ok=True)
        for stem, (fn, args) in manifest.items():
            wav_path = os.path.join(self.cache_dir, f"{stem}.wav")
            if not os.path.exists(wav_path):
                left, right = fn(*args)
                write_stereo_wav(wav_path, left, right, rate=SAMPLE_RATE)
            self.sounds[stem] = pygame.mixer.Sound(wav_path)

    # -------------------------------------------------------------------------
    #  SIMULATION SYNC, PAUSE/RESUME & DEBUG TELEMETRY
    # -------------------------------------------------------------------------

    def set_sim_tick(self, tick: int | None) -> None:
        """Bind authoritative 60 Hz simulation tick for deterministic cooldowns & telemetry."""
        self.sim_tick = tick

    def reset_match_audio_state(self) -> None:
        """Reset per-match deduplication, tick cooldowns, scheduled bells & BGM intensity on restart."""
        self._last_play_tick.clear()
        self._seen_instance_ids.clear()
        self._seen_instance_order.clear()
        self._scheduled.clear()
        self._match_bgm_variant = "bgm_match"
        self.sim_tick = None

    def set_paused(self, paused: bool) -> None:
        """Cleanly pause or resume match mixer channels & scheduled cues while keeping Pause UI audible."""
        if not self.enabled or paused == self.paused:
            self.paused = paused
            return
        self.paused = paused
        try:
            if paused:
                self._paused_channels: list[int] = []
                for idx in range(TOTAL_CHANNELS):
                    ch = pygame.mixer.Channel(idx)
                    if ch.get_busy():
                        ch.pause()
                        self._paused_channels.append(idx)
                if self._music_loaded:
                    pygame.mixer.music.pause()
            else:
                for idx in getattr(self, "_paused_channels", list(range(TOTAL_CHANNELS))):
                    pygame.mixer.Channel(idx).unpause()
                self._paused_channels = []
                if self._music_loaded:
                    pygame.mixer.music.unpause()
        except Exception:
            pass

    def get_debug_telemetry(self, limit: int = 32) -> list[dict[str, Any]]:
        if limit <= 0:
            return list(self.telemetry_log)
        return list(self.telemetry_log)[-limit:]

    def active_voice_count(self) -> int:
        if not self.enabled or not self._all_channels:
            return 0
        return sum(1 for ch in self._all_channels if ch.get_busy())

    def _record_telemetry(
        self,
        *,
        event: str,
        cue: str,
        asset: str | None,
        source: str,
        bus: str,
        sim_tick: int | None,
        actor_id: Any,
        gain: float,
        suppressed: str | None,
    ) -> None:
        self.telemetry_log.append({
            "event": event,
            "cue": cue,
            "asset": asset,
            "source": source,
            "bus": bus,
            "sim_tick": sim_tick,
            "actor_id": actor_id,
            "enqueue_ms": round(time.monotonic() * 1000.0, 2),
            "gain": round(gain, 4),
            "voice_count": self.active_voice_count() if self._telemetry_poll_voices else len(self._channel_priorities),
            "suppressed": suppressed,
        })

    # -------------------------------------------------------------------------
    #  USER AUDIO CONTROLS (MUTE / BGM TOGGLE / MASTER VOLUME)
    # -------------------------------------------------------------------------

    def _flash_toast(self, msg: str, dur: float = 1.6) -> None:
        self.toast_text = msg
        self.toast_timer = dur

    def toggle_mute(self) -> None:
        self.muted = not self.muted
        self._apply_bus_volumes()
        if self.muted:
            self._scheduled.clear()
            pygame.mixer.stop()
            self.stop_bgm()
        else:
            cur = self.mode
            self.mode = "idle"
            self.set_mode(cur)
        self._flash_toast("AUDIO: MUTED (F9)" if self.muted else f"AUDIO: ON ({int(round(self.master_volume * 100))}%)")

    def toggle_bgm(self) -> None:
        self.bgm_enabled = not self.bgm_enabled
        if not self.bgm_enabled:
            self.stop_bgm()
            self._flash_toast("MUSIC: OFF (F8)")
        else:
            self._sync_bgm_for_mode(force=True)
            self._flash_toast("MUSIC: ON (F8)")

    def adjust_volume(self, delta: float) -> None:
        self.muted = False
        self.master_volume = max(0.0, min(1.0, round(self.master_volume + delta, 2)))
        self._apply_bus_volumes()
        self._flash_toast(f"VOLUME: {int(round(self.master_volume * 100))}%")

    # -------------------------------------------------------------------------
    #  CORE SEMANTIC & SPATIAL PLAYBACK, PRIORITY ALLOCATION & DEDUPLICATION
    # -------------------------------------------------------------------------

    def _pick_stem(self, name: str, variant: int | None = None) -> str | None:
        if name in self.pack_overrides:
            return str(self.pack_overrides[name]["asset"])
        if name in VARIANT_GROUPS:
            pool = VARIANT_GROUPS[name]
            if variant is not None:
                return pool[max(0, min(len(pool) - 1, variant))]
            if len(pool) == 1:
                return pool[0]
            prev = self._last_var_idx.get(name, -1)
            idx = random.randrange(len(pool))
            if idx == prev:
                idx = (idx + 1) % len(pool)
            self._last_var_idx[name] = idx
            return pool[idx]
        if name in self.sounds:
            return name
        return None

    def _pan_gains(self, x: float | None) -> tuple[float, float]:
        """Constant-power stereo panning across the 1280px arena (-0.58 left .. +0.58 right)."""
        if x is None:
            return 1.0, 1.0
        norm = max(-1.0, min(1.0, (x - WORLD_W * 0.5) / (WORLD_W * 0.44)))
        pan = norm * 0.58
        ang = (pan + 1.0) * (math.pi * 0.25)
        return min(1.0, math.cos(ang) * 1.4142), min(1.0, math.sin(ang) * 1.4142)

    def _bus_volume(self, bus: str) -> float:
        if bus == "crowd":
            return self.crowd_volume
        if bus == "voice":
            return self.voice_volume * self.sfx_volume
        if bus == "ui":
            return self.ui_volume * self.sfx_volume
        if bus == "music":
            return self.bgm_volume
        return self.sfx_volume

    def _select_channel(self, bus: str, group: str, priority: int, use_bell_bus: bool) -> tuple[int, pygame.mixer.Channel | None]:
        if use_bell_bus or bus == "bell" or group == "bell":
            return CH_BELL, self._bell_ch
        if group == "voice_ref":
            return CH_VOICE_REF, self._voice_ref_ch
        if group == "voice_ann" or bus == "voice":
            return CH_VOICE_ANN, self._voice_ann_ch
        if group == "crowd_react" or bus == "crowd":
            return CH_CROWD_REACT, self._crowd_react_ch

        # Fast single-lock O(1) free-channel lookup via SDL_mixer first
        free_ch = pygame.mixer.find_channel(False)
        if free_ch is not None:
            idx = self._dyn_rr_cursor
            self._dyn_rr_cursor = RESERVED_CHANNELS + ((idx - RESERVED_CHANNELS + 1) % (TOTAL_CHANNELS - RESERVED_CHANNELS))
            return idx, free_ch
        # All 24 dynamic voices busy: steal lowest-priority slot <= new priority
        best_idx = -1
        lowest_prio = 999
        for ch_idx in range(RESERVED_CHANNELS, TOTAL_CHANNELS):
            p = self._channel_priorities.get(ch_idx, 1)
            if p < lowest_prio:
                lowest_prio = p
                best_idx = ch_idx
        if best_idx >= 0 and priority >= lowest_prio and self._all_channels:
            return best_idx, self._all_channels[best_idx]
        return -1, None

    def emit_audio(
        self,
        event_id: str,
        sim_tick: int | None = None,
        actor_id: Any = None,
        context: dict[str, Any] | None = None,
        *,
        event_instance_id: str | None = None,
        x: float | None = None,
        volume: float = 1.0,
        variant: int | None = None,
        use_bell_bus: bool = False,
    ) -> bool:
        """Authoritative semantic audio event dispatcher with dedup, tick cooldowns & telemetry."""
        cue = SEMANTIC_EVENT_TO_CUE.get(event_id, event_id)
        ctx = context or {}
        if x is None and "x" in ctx:
            x = ctx["x"]
        if volume == 1.0 and "volume" in ctx:
            volume = float(ctx["volume"])
        eff_tick = sim_tick if sim_tick is not None else self.sim_tick

        # 1. Event-instance deduplication (prevents double firing from repeated callbacks / rollback)
        if event_instance_id is not None:
            if event_instance_id in self._seen_instance_ids:
                self._record_telemetry(
                    event=event_id, cue=cue, asset=None, source="dedup",
                    bus="none", sim_tick=eff_tick, actor_id=actor_id, gain=0.0, suppressed="duplicate_instance",
                )
                return False
            self._seen_instance_ids.add(event_instance_id)
            self._seen_instance_order.append(event_instance_id)
            while len(self._seen_instance_order) > self._max_seen_instances:
                old = self._seen_instance_order.popleft()
                self._seen_instance_ids.discard(old)

        if not self.enabled or self.muted:
            self._record_telemetry(
                event=event_id, cue=cue, asset=None, source="none",
                bus="none", sim_tick=eff_tick, actor_id=actor_id, gain=0.0,
                suppressed="muted" if self.muted else "mixer_disabled",
            )
            return False

        # 2. Resolve WrestleFest pack override first, else procedural fallback
        ov = self.pack_overrides.get(cue)
        if ov is not None:
            stem = str(ov["asset"])
            source = "wrestlefest_pack"
            bus = str(ov.get("bus", "impact"))
            group = str(ov.get("group", bus))
            priority = int(ov.get("priority", 3))
            base_g = float(ov.get("gain", 0.78))
            cd_ticks = int(ov.get("cooldown_ticks", 0))
            cd_sec = cd_ticks / 60.0
        else:
            stem = self._pick_stem(cue, variant=variant)
            source = "procedural_fallback"
            is_crowd = cue.startswith("crowd_")
            is_ui = cue.startswith("ui_")
            bus = "crowd" if is_crowd else ("ui" if is_ui else ("bell" if use_bell_bus else "impact"))
            group = "crowd_react" if is_crowd else bus
            priority = 6 if is_crowd else 3
            base_g = CUE_GAINS.get(cue, CUE_GAINS.get(stem or "", 0.72))
            cd_sec = CUE_COOLDOWNS.get(cue, 0.0)
            cd_ticks = int(round(cd_sec * 60.0))

        if stem is None or stem not in self.sounds:
            self._record_telemetry(
                event=event_id, cue=cue, asset=stem, source=source,
                bus=bus, sim_tick=eff_tick, actor_id=actor_id, gain=0.0, suppressed="missing_asset",
            )
            return False

        # 3. Deterministic simulation-tick cooldown when in match simulation; monotonic fallback in menus
        if eff_tick is not None:
            if cd_ticks > 0:
                prev_tk = self._last_play_tick.get(cue, -999999)
                if eff_tick >= prev_tk and (eff_tick - prev_tk) < cd_ticks:
                    self._record_telemetry(
                        event=event_id, cue=cue, asset=stem, source=source,
                        bus=bus, sim_tick=eff_tick, actor_id=actor_id, gain=0.0, suppressed="cooldown_tick",
                    )
                    return False
            self._last_play_tick[cue] = eff_tick
        else:
            now = time.monotonic()
            if cd_sec > 0.0:
                prev_t = self._last_play_t.get(cue, 0.0)
                if (now - prev_t) < cd_sec:
                    self._record_telemetry(
                        event=event_id, cue=cue, asset=stem, source=source,
                        bus=bus, sim_tick=None, actor_id=actor_id, gain=0.0, suppressed="cooldown_wall",
                    )
                    return False
            self._last_play_t[cue] = now

        bus_g = self._bus_volume(bus)
        headroom = 1.0 if bus in ("music", "bell") else SFX_HEADROOM_SCALE
        gain = max(0.0, min(0.95, self.master_volume * bus_g * base_g * volume * headroom))
        if gain <= 0.004:
            self._record_telemetry(
                event=event_id, cue=cue, asset=stem, source=source,
                bus=bus, sim_tick=eff_tick, actor_id=actor_id, gain=gain, suppressed="zero_gain",
            )
            return False

        centered = (cue in CENTERED_CUES or bus in ("crowd", "voice", "ui", "bell", "music"))
        pan_x = None if centered else x
        gl, gr = self._pan_gains(pan_x)

        ch_idx, ch = self._select_channel(bus, group, priority, use_bell_bus)
        if ch is None:
            self._record_telemetry(
                event=event_id, cue=cue, asset=stem, source=source,
                bus=bus, sim_tick=eff_tick, actor_id=actor_id, gain=gain, suppressed="voice_limit_priority",
            )
            return False

        snd = self.sounds[stem]
        if bus == "impact" and VARY_IMPACTS:
            # S2: no two hits alike - a touch of pitch and level variety on body sounds
            snd = self._pitched(stem, snd)
            gain *= random.uniform(*VARY_GAIN)
        ch.play(snd)
        ch.set_volume(gain * gl, gain * gr)
        if ch_idx >= RESERVED_CHANNELS:
            self._channel_priorities[ch_idx] = priority

        self._record_telemetry(
            event=event_id, cue=cue, asset=stem, source=source,
            bus=bus, sim_tick=eff_tick, actor_id=actor_id, gain=gain, suppressed=None,
        )
        return True

    def play(
        self,
        name: str,
        x: float | None = None,
        volume: float = 1.0,
        variant: int | None = None,
        use_bell_bus: bool = False,
    ) -> None:
        """Backward-compatible cue playback routed cleanly through `emit_audio`."""
        ok = self.emit_audio(
            name,
            sim_tick=self.sim_tick,
            x=x,
            volume=volume,
            variant=variant,
            use_bell_bus=use_bell_bus,
        )
        layers = IMPACT_LAYERS.get(name)
        if layers is not None:
            wkey, wgain = WEIGHT_LAYER.get(str(getattr(self, "impact_weight", "heavy")), ("heavy", 1.0))
            self.impact_weight = "heavy"
            if ok:
                for cue, g in layers:
                    self.emit_audio(cue.format(w=wkey), sim_tick=self.sim_tick, x=x, volume=volume * g * wgain)

    def play_move_callout(self, move_name: str, sim_tick: int | None = None, actor_id: Any = None) -> bool:
        """Emit authentic WrestleFest play-by-play move call when verified for `move_name`."""
        cue = MOVE_NAME_TO_CALL_CUE.get((move_name or "").upper())
        if not cue or cue not in self.pack_overrides:
            return False
        inst = f"call:{cue}:{sim_tick}:{actor_id}" if sim_tick is not None else None
        return self.emit_audio(cue, sim_tick=sim_tick, actor_id=actor_id, event_instance_id=inst)

    def play_wrestler_intro(self, roster_id: str) -> bool:
        """Emit authentic Howard Finkel ring entrance announcement for matching legends."""
        cue = ROSTER_INTRO_CUES.get((roster_id or "").lower())
        if not cue or cue not in self.pack_overrides:
            return False
        return self.emit_audio(cue)

    def play_crowd_pop(self, strength: float = 0.65) -> None:
        if strength >= 0.85:
            self.play("crowd_pop_big")
        elif strength >= 0.45:
            self.play("crowd_pop_med")
        else:
            self.play("crowd_pop_light")

    def play_bell_start(self) -> None:
        """Classic Match-Start Double Ring Bell: DING! — DING!"""
        self._scheduled = [item for item in self._scheduled if not item[4]]
        self.play("bell", volume=0.95, use_bell_bus=True)
        self._scheduled.append((0.24, "bell_hi", None, 0.88, True))

    def play_bell_finish(self) -> None:
        """Iconic Match-End Rapid Triple Ring Bell: DING! DING! DING!"""
        self._scheduled = [item for item in self._scheduled if not item[4]]
        self.play("bell", volume=1.00, use_bell_bus=True)
        self._scheduled.append((0.22, "bell_hi", None, 0.94, True))
        self._scheduled.append((0.44, "bell", None, 0.98, True))

    # -------------------------------------------------------------------------
    #  DYNAMIC ARENA CROWD BED & WRESTLEFEST YM2151 BGM STATE MACHINE
    # -------------------------------------------------------------------------

    def set_match_bgm_variant(self, variant_key: str) -> None:
        """Switch live match BGM cleanly between 'bgm_match', 'bgm_danger' (0x0B), and 'bgm_rumble' (0x04)."""
        if variant_key == self._match_bgm_variant:
            return
        self._match_bgm_variant = variant_key
        if self.mode == "match" and not self._music_loaded:
            self._sync_bgm_for_mode(force=False)

    def set_mode(self, new_mode: str) -> None:
        """Switch audio scene ('select', 'match', 'victory') — manages Crowd Beds & Arcade BGM."""
        if not self.enabled or new_mode == self.mode:
            return
        self.mode = new_mode
        if new_mode != "match":
            self._match_bgm_variant = "bgm_match"
        if self.muted:
            return

        if new_mode == "match":
            self._start_crowd_beds()
        elif new_mode == "victory":
            self._start_crowd_beds()
            self._crowd_smooth = max(self._crowd_smooth, 0.85)
        else:
            self._stop_crowd_beds()

        self._sync_bgm_for_mode(force=False)
        self._apply_bus_volumes()

    def _start_crowd_beds(self) -> None:
        if self._crowd_low_ch is not None and not self._crowd_low_ch.get_busy() and "crowd_bed_low" in self.sounds:
            self._crowd_low_ch.play(self.sounds["crowd_bed_low"], loops=-1, fade_ms=450)
        if self._crowd_roar_ch is not None and not self._crowd_roar_ch.get_busy() and "crowd_bed_roar" in self.sounds:
            self._crowd_roar_ch.play(self.sounds["crowd_bed_roar"], loops=-1, fade_ms=450)

    def _stop_crowd_beds(self) -> None:
        if self._crowd_low_ch is not None and self._crowd_low_ch.get_busy():
            self._crowd_low_ch.fadeout(320)
        if self._crowd_roar_ch is not None and self._crowd_roar_ch.get_busy():
            self._crowd_roar_ch.fadeout(320)
        self._crowd_smooth = 0.0

    def _resolve_bgm_sound_key(self, logical_bgm: str) -> str:
        ov = self.pack_overrides.get(logical_bgm)
        if ov is not None and str(ov["asset"]) in self.sounds:
            return str(ov["asset"])
        if logical_bgm in self.sounds:
            return logical_bgm
        if logical_bgm == "bgm_intro":
            for alt in ("bgm_title", "bgm_menu"):
                alt_ov = self.pack_overrides.get(alt)
                if alt_ov is not None and str(alt_ov["asset"]) in self.sounds:
                    return str(alt_ov["asset"])
                if alt in self.sounds:
                    return alt
        return "bgm_match" if "bgm_match" in self.sounds else ""

    def _sync_bgm_for_mode(self, force: bool = False) -> None:
        if not self.enabled or self.muted or not self.bgm_enabled:
            return
        if self._music_loaded:
            if self.mode in ("intro", "select", "match", "victory"):
                try:
                    busy = pygame.mixer.music.get_busy()
                    if force or self._current_bgm_key != "custom_bgm" or not busy:
                        pygame.mixer.music.play(loops=-1, fade_ms=350)
                        self._current_bgm_key = "custom_bgm"
                    self._apply_bus_volumes()
                except Exception:
                    pass
                return
            self.stop_bgm(fade_ms=250)
            return
        if self._bgm_ch is None:
            return
        if self.mode == "intro":
            logical, loops = "bgm_intro", -1
        elif self.mode == "select":
            logical, loops = "bgm_menu", -1
        elif self.mode == "match":
            logical, loops = self._match_bgm_variant, -1
        elif self.mode == "victory":
            logical, loops = "bgm_victory", 0
        else:
            self._bgm_ch.fadeout(250)
            self._current_bgm_key = ""
            return

        target_key = self._resolve_bgm_sound_key(logical)
        if not target_key or target_key not in self.sounds:
            return
        if not force and target_key == self._current_bgm_key and self._bgm_ch.get_busy():
            return
        self._bgm_ch.play(self.sounds[target_key], loops=loops, fade_ms=240 if loops == -1 else 20)
        self._current_bgm_key = target_key
        self._apply_bus_volumes()

    def _apply_bus_volumes(self) -> None:
        if not self.enabled:
            return
        mv = 0.0 if self.muted else self.master_volume
        if self._crowd_low_ch is not None:
            low_v = mv * self.crowd_volume * (0.18 + 0.10 * self._crowd_smooth)
            self._crowd_low_ch.set_volume(low_v, low_v)
        if self._crowd_roar_ch is not None:
            roar_v = mv * self.crowd_volume * (0.44 * (self._crowd_smooth ** 1.15))
            self._crowd_roar_ch.set_volume(roar_v, roar_v)
        if self._music_loaded:
            mode_mult = 1.12 if self.mode in ("intro", "select") else (1.15 if self.mode == "victory" else 0.95)
            bgm_v = max(0.0, min(1.0, mv * self.bgm_volume * mode_mult * self._bgm_duck))
            try:
                pygame.mixer.music.set_volume(bgm_v)
            except Exception:
                pass
        if self._bgm_ch is not None:
            mode_mult = 1.14 if self.mode == "intro" else (1.05 if self.mode == "select" else (1.20 if self.mode == "victory" else 0.95))
            bgm_v = max(0.0, min(1.0, mv * self.bgm_volume * mode_mult * self._bgm_duck))
            self._bgm_ch.set_volume(bgm_v, bgm_v)

    def update(self, dt: float, crowd_excitement: float = 0.0, duck_bgm: bool = False) -> None:
        """Advance scheduled bell dings, smooth crowd-bed dynamics, BGM ducking & HUD audio toast."""
        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)

        if not self.enabled or self.paused:
            return

        if self._scheduled:
            still_pending = []
            for rem_t, name, x, vol, bell_bus in self._scheduled:
                rem_t -= dt
                if rem_t <= 0.0:
                    self.play(name, x=x, volume=vol, use_bell_bus=bell_bus)
                else:
                    still_pending.append((rem_t, name, x, vol, bell_bus))
            self._scheduled = still_pending

        target_c = max(0.0, min(1.0, crowd_excitement))
        if self.mode == "victory":
            target_c = max(target_c, 0.55)
        rate_c = 6.5 if target_c > self._crowd_smooth else 1.8
        self._crowd_smooth += (target_c - self._crowd_smooth) * min(1.0, dt * rate_c)

        # Gently duck BGM when referee/announcer voice is speaking or crowd surges
        voice_active = (
            (self._voice_ref_ch is not None and self._voice_ref_ch.get_busy())
            or (self._voice_ann_ch is not None and self._voice_ann_ch.get_busy())
        )
        target_duck = 0.48 if (duck_bgm or voice_active or self._crowd_smooth > 0.72) else 1.0
        self._bgm_duck += (target_duck - self._bgm_duck) * min(1.0, dt * 6.0)

        self._apply_bus_volumes()
