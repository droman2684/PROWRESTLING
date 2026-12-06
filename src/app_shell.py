"""Authoritative Application Shell & Screen State Machine (M1–M4).

Coordinates all player-facing screens cleanly with full keyboard + gamepad parity:
  home -> select / career / training / options / controls / quit
  select / career -> [confirm overwrite if New Career over existing save] -> entrance (M3) -> match
  match -> pause (Resume / Controls / Settings / Restart [Confirm] / Exit [Confirm])
  match victory -> post-match PPV celebration & results panel (M4) -> Rematch / Career / Setup / Home
"""

from __future__ import annotations

import os
import random
from typing import Any, Callable
import pygame

from booking_mode import BookingScreen, BookingState
from career_mode import CAREER_LADDERS, CareerHubScreen, CareerState
from custom_legends import CreateLegendScreen, CustomLegendStore, recolor_gear_surface
from event_presentation import EntranceSequence, MatchResultsOverlay, build_event_context
from hall_of_fame_ui import HallOfFameScreen
from match_rating import MatchRecordsStore, compute_match_rating
from menu_system import (
    ConfirmDialog,
    ControlsScreen,
    HomeScreen,
    OptionsScreen,
    PauseMenuOverlay,
)
from opening_scene import OpeningScene
from ppv_show_mode import PPVShowScreen, PPVShowState
from records_exporter import export_full_dossier_markdown, export_match_telemetry_json, export_records_csv
from ring import RING_THEMES
from roster import ROSTER
from select_screen import WrestlerSelectScreen
from settings_store import SettingsStore
from tournament_mode import TournamentHubScreen, TournamentState
from ui_kit import INPUT

WINDOW_W, WINDOW_H = 1280, 720



def apply_match_view(cfg: dict, settings) -> dict:
    """Stamp a match cfg with its sim style from the MATCH VIEW setting (Classic 2D or Sim 3D).
    An explicit cfg["sim_style"] (e.g. a rematch) wins. Sim 3D falls back to Classic when the
    3D renderer is unavailable (no OpenGL 3.3 / missing models)."""
    out = dict(cfg)
    if "sim_style" not in out:
        want_3d = getattr(settings, "match_view", "CLASSIC 2D") == "SIM 3D"
        if want_3d:
            import present3d
            want_3d = present3d.available()
        out["sim_style"] = "sim3d" if want_3d else "classic"
    return out

class AppShell:
    """Testable, controller-first application navigation and match lifecycle coordinator."""

    def __init__(
        self,
        sim,
        sfx,
        portraits: dict[str, pygame.Surface],
        career_state: CareerState,
        settings_store: SettingsStore,
        p2_is_human: bool = False,
        on_loading: Callable[[str, int], None] | None = None,
        start_with_intro: bool = False,
        display_presenter=None,
        tournament_state: TournamentState | None = None,
        ppv_state: PPVShowState | None = None,
        records_store: MatchRecordsStore | None = None,
        custom_legends: CustomLegendStore | None = None,
        booking_state: BookingState | None = None,
    ) -> None:
        self.sim = sim
        self.sfx = sfx
        self.portraits = portraits
        self.career_state = career_state
        self.settings_store = settings_store
        self.on_loading = on_loading
        self.display_presenter = display_presenter

        save_dir = os.path.dirname(career_state.save_path) if getattr(career_state, "save_path", None) else None
        self.save_dir = save_dir
        self.records_store = records_store if records_store is not None else MatchRecordsStore(
            os.path.join(save_dir, "match_records.json") if save_dir else None
        )
        if custom_legends is not None:
            self.custom_legends = custom_legends
        else:
            self.custom_legends = CustomLegendStore(os.path.join(save_dir, "custom_legends.json") if save_dir else None)
        self.sim.custom_legends = self.custom_legends
        if hasattr(self.career_state, "custom_lookup"):
            self.career_state.custom_lookup = self.custom_legends.lookup
        if tournament_state is not None:
            self.tournament_state = tournament_state
        else:
            self.tournament_state = TournamentState(os.path.join(save_dir, "kotr_save.json") if save_dir else None)
            self.tournament_state.load()
        if ppv_state is not None:
            self.ppv_state = ppv_state
        else:
            self.ppv_state = PPVShowState(os.path.join(save_dir, "ppv_show_save.json") if save_dir else None)
            self.ppv_state.load()
        if booking_state is not None:
            self.booking_state = booking_state
        else:
            self.booking_state = BookingState(os.path.join(save_dir, "booking_save.json") if save_dir else None)
            self.booking_state.load()

        # Apply persisted user preferences immediately on startup
        self.settings_store.apply_to_runtime(sim=self.sim, sfx=self.sfx, presenter=self.display_presenter)

        self.home_ui = HomeScreen(portraits, career_state=career_state, settings_store=settings_store)
        self.home_ui.booking_state = self.booking_state
        self.home_ui.tournament_state = self.tournament_state
        self.home_ui.ppv_state = self.ppv_state
        self.home_ui.refresh(reset_focus=True)
        self.opening_ui = OpeningScene(portraits, reduced_motion=settings_store.settings.reduced_motion)
        self.select_ui = WrestlerSelectScreen(portraits, p2_is_human=p2_is_human, career_state=career_state)
        self.career_ui = CareerHubScreen(portraits, career_state)
        self.tournament_ui = TournamentHubScreen(portraits, self.tournament_state)
        self.ppv_ui = PPVShowScreen(portraits, self.ppv_state)
        self.booking_ui = BookingScreen(portraits, self.booking_state, career_state=career_state)
        self.create_legend_ui = CreateLegendScreen(portraits, self.custom_legends)
        self.hof_ui = HallOfFameScreen(portraits, career_state=career_state, records_store=self.records_store)
        self.options_ui = OptionsScreen(settings_store, from_pause=False, presenter=display_presenter)
        self.controls_ui = ControlsScreen(sim.bindings)
        self.pause_ui = PauseMenuOverlay(settings_store, sim.bindings, presenter=display_presenter)

        # Modal confirm dialog outside active match (e.g., replacing an existing career save!)
        self.modal_confirm: ConfirmDialog | None = None

        self.app_mode: str = "home"
        self._mode_stack: list[str] = []
        self.running: bool = True
        self.career_match_recorded: bool = False
        self.tournament_match_recorded: bool = False
        self.ppv_match_recorded: bool = False
        self.booking_match_recorded: bool = False
        self.records_match_recorded: bool = False
        self.last_career_outcome: dict[str, Any] | None = None
        self.last_tournament_outcome: dict[str, Any] | None = None
        self.pending_match_cfg: dict[str, Any] | None = None
        self._prev_pad_count: int = 0
        self._input_guard_timer: float = 0.0
        self._toast_text: str = ""
        self._toast_timer: float = 0.0

        # M3 / M4 PPV Presentation State Machine & Post-Match Results Panel
        self.entrance_seq = EntranceSequence()
        self.results_ui = MatchResultsOverlay()
        self.event_ctx = None

        if start_with_intro:
            self.start_opening_scene()

    def start_opening_scene(self) -> None:
        """Start or replay the WrestleFest-style arcade opening / attract sequence."""
        self.opening_ui.reset(reduced_motion=self.settings_store.settings.reduced_motion)
        self.set_mode("intro")
        self._input_guard_timer = 0.08

    def flash_notice(self, msg: str, duration: float = 2.4) -> None:
        self._toast_text = msg
        self._toast_timer = duration

    def set_mode(self, mode: str) -> None:
        self.app_mode = mode
        self._input_guard_timer = 0.14
        if mode in ("intro", "home"):
            self._mode_stack.clear()
        if mode == "home" and hasattr(self, "home_ui"):
            self.home_ui.refresh()  # CONTINUE + status chips reflect the latest saves
        if mode == "intro":
            self.pause_ui.close()
            self.sim.clock.paused = False
            self.sfx.set_mode("intro")
        elif mode in ("home", "select", "career", "tournament", "ppv_show", "booking", "create_legend", "hall_of_fame", "options", "controls"):
            self.pause_ui.close()
            self.sim.clock.paused = False
            self.sfx.set_mode("select")
        elif mode == "wrestlefest":
            self.pause_ui.close()
            self.sim.clock.paused = True
            pygame.mixer.music.stop()

    def push_mode(self, mode: str) -> None:
        if self.app_mode != mode:
            self._mode_stack.append(self.app_mode)
        self.set_mode(mode)

    def pop_mode(self, default: str = "home") -> None:
        target = self._mode_stack.pop() if self._mode_stack else default
        self.set_mode(target)

    def open_options(self, return_to: str | None = None) -> None:
        if return_to is not None:
            self._mode_stack.append(return_to)
        else:
            self._mode_stack.append(self.app_mode)
        self.options_ui.from_pause = False
        self.options_ui.cursor = 0
        self.set_mode("options")

    def open_controls(self, return_to: str | None = None) -> None:
        if return_to is not None:
            self._mode_stack.append(return_to)
        else:
            self._mode_stack.append(self.app_mode)
        self.set_mode("controls")

    def _request_new_career(self, cfg: dict[str, Any]) -> None:
        """Protect existing career saves with explicit confirmation before overwriting."""
        if self.career_state.active and self.career_state.has_existing_save_file():
            pe = self.career_state.player_entry
            ic_s = "IC Champ" if self.career_state.ladders["IC"]["champion"] else f"IC Rung {self.career_state.ladders['IC']['rung'] + 1}/6"
            w_s = "World Champ" if self.career_state.ladders["WORLD"]["champion"] else f"World Rung {self.career_state.ladders['WORLD']['rung'] + 1}/6"
            t_s = "Tag Champ" if self.career_state.ladders["TAG"]["champion"] else f"Tag Rung {self.career_state.ladders['TAG']['rung'] + 1}/6"
            self.modal_confirm = ConfirmDialog(
                title="REPLACE EXISTING CAREER SAVE?",
                lines=[
                    f"Current Save: {pe['name']} ({self.career_state.wins}W - {self.career_state.losses}L)",
                    f"Progress: {ic_s}  •  {w_s}  •  {t_s}",
                    "Starting a New Career will replace this save (a .bak backup is kept).",
                ],
                confirm_label="REPLACE SAVE",
                cancel_label="KEEP SAVED CAREER",
                action_id="confirm_new_career",
                payload=dict(cfg),
                danger=True,
                default_confirm=False,
            )
            return
        self._commit_new_career(cfg)

    def _commit_new_career(self, cfg: dict[str, Any]) -> None:
        ok = self.career_state.new_career(
            cfg["roster_ids"][0],
            ladder_key=str(cfg.get("career_ladder", "IC")),
            grapple_mode=str(cfg.get("grapple_mode", "MASH")),
            create_backup=True,
        )
        if not ok and self.career_state.last_save_error:
            self.flash_notice(f"SAVE ERROR: {self.career_state.last_save_error}", 4.0)
        self.career_ui.menu_cursor = 0
        self.set_mode("career")

    def launch_match(self, cfg: dict[str, Any], keep_streak: bool = False, skip_entrance: bool = False) -> None:
        """Launch Career Hub or a playable match (honoring overwrite confirmation & M3 entrance settings)."""
        if cfg.get("match_mode") == "CAREER":
            if cfg.get("career_continue") and self.career_state.active:
                self.career_state.switch_ladder(cfg.get("career_ladder"))
                self.career_state.grapple_mode = str(cfg.get("grapple_mode", self.career_state.grapple_mode))
                ok = self.career_state.save()
                if not ok and self.career_state.last_save_error:
                    self.flash_notice(f"SAVE ERROR: {self.career_state.last_save_error}", 4.0)
                self.career_ui.menu_cursor = 0
                self.set_mode("career")
                return
            self._request_new_career(cfg)
            return

        cfg = apply_match_view(cfg, self.settings_store.settings)
        self.career_match_recorded = False
        self.tournament_match_recorded = False
        self.ppv_match_recorded = False
        self.booking_match_recorded = False
        self.records_match_recorded = False
        self.last_career_outcome = None
        self.last_tournament_outcome = None
        self.pending_match_cfg = dict(cfg)
        self.pause_ui.close()
        self.sim.clock.paused = False
        self.sim.edge_queue.clear()

        # Start authoritative match simulation cleanly (may defer opening bell if M3 entrance runs)
        use_entrance = (
            (not skip_entrance)
            and cfg.get("sim_style") != "sim3d"          # 3D matches open straight on the broadcast view
            and self.entrance_seq is not None
            and self.settings_store.settings.entrances_mode != "OFF"
            and cfg.get("match_mode") != "TRAINING"
        )
        self.sim.start_match(
            cfg,
            self.sfx,
            keep_streak=keep_streak,
            on_loading=self.on_loading,
            play_start_bell=(not use_entrance),
        )
        self.settings_store.apply_to_runtime(
            sim=self.sim,
            sfx=self.sfx,
            preserve_ai_difficulty=bool(cfg.get("ai_difficulty")),
        )
        self.event_ctx = build_event_context(self.sim, cfg, career_state=self.career_state)
        if self.results_ui is not None:
            self.results_ui.reset()

        if use_entrance and self.entrance_seq is not None:
            self.event_ctx = self.entrance_seq.begin(
                sim=self.sim,
                cfg=cfg,
                mode=self.settings_store.settings.entrances_mode,
                career_state=self.career_state,
                sfx=self.sfx,
                reduced_motion=self.settings_store.settings.reduced_motion,
            )
            self.app_mode = "entrance"
            self._input_guard_timer = 0.16
        else:
            self.app_mode = "match"
            self._input_guard_timer = 0.12

    def _launch_rematch(self) -> None:
        """Safe rematch launcher: prevents post-win Career rung/HOF farming and refreshes post-loss rematches."""
        if self.sim.career_meta is not None and self.career_state.active:
            if self.last_career_outcome is not None and not self.last_career_outcome.get("won", False):
                self.launch_match(self.career_state.build_next_match_cfg())
                return
            rem = self.sim.rematch_cfg()
            rem["career_meta"] = None
            self.launch_match(rem)
            return
        self.launch_match(self.sim.rematch_cfg())

    def return_from_match(self, target: str = "auto") -> None:
        self.pause_ui.close()
        self.sim.clock.paused = False
        if hasattr(self.sfx, "set_paused"):
            self.sfx.set_paused(False)
        self.sim.edge_queue.clear()
        if self.entrance_seq is not None:
            self.entrance_seq.abort(self.sfx)
        if self.results_ui is not None:
            self.results_ui.reset()
        if target == "home":
            self.set_mode("home")
        elif target == "tournament" or (target == "auto" and getattr(self.sim, "tournament_meta", None) is not None):
            self.tournament_ui.open()
            self.set_mode("tournament")
        elif target == "booking" or (target == "auto" and getattr(self.sim, "booking_meta", None) is not None):
            self.booking_ui.open()
            self.set_mode("booking")
        elif target == "ppv_show" or (target == "auto" and getattr(self.sim, "ppv_meta", None) is not None):
            self.ppv_ui.open()
            self.set_mode("ppv_show")
        elif target == "select":
            self.select_ui.reset_to_setup(jump_to_fighters=False)
            self.set_mode("select")
        elif target == "career" or (target == "auto" and self.sim.career_meta is not None and self.career_state.active):
            self.career_ui.menu_cursor = 0
            self.set_mode("career")
        else:
            self.select_ui.reset_to_setup(jump_to_fighters=False)
            self.set_mode("select")

    def open_pause_menu(self, reason: str = "") -> None:
        if self.app_mode != "match" or self.sim.match.is_victory or self.sim.rumble.p1_eliminated_menu:
            return
        if not self.pause_ui.active:
            self.sim.clock.paused = True
            self.sim.clock.accumulator = 0.0
            self.sim.edge_queue.clear()
            if hasattr(self.sfx, "set_paused"):
                self.sfx.set_paused(True)
            self.pause_ui.open(reason=reason)
            self._input_guard_timer = 0.14
            self.sfx.play("ui_move")

    def resume_from_pause(self) -> None:
        self.pause_ui.close()
        self.sim.clock.paused = False
        self.sim.clock.accumulator = 0.0
        self.sim.edge_queue.clear()
        if hasattr(self.sfx, "set_paused"):
            self.sfx.set_paused(False)
        self._input_guard_timer = 0.14
        self.sfx.play("ui_confirm")

    def _exit_target_label(self) -> str:
        if getattr(self.sim, "tournament_meta", None) is not None:
            return "King of the Ring Bracket"
        if getattr(self.sim, "booking_meta", None) is not None:
            return "Booking Desk"
        if getattr(self.sim, "ppv_meta", None) is not None:
            return "PPV Show Card"
        if self.sim.career_meta is not None and self.career_state.active:
            return "Championship Career Hub"
        return "Match Setup"

    def _handle_pause_result(self, res: str) -> None:
        if res == "resume":
            self.resume_from_pause()
        elif res == "restart":
            self.sfx.play("ui_start_match")
            self.launch_match(self.sim.rematch_cfg())
        elif res == "exit":
            self.sfx.play("ui_cancel")
            self.return_from_match("auto")
        elif res == "move":
            self.sfx.play("ui_move")
        elif res == "subview":
            self.sfx.play("ui_confirm")
        elif res == "changed":
            self.sfx.play("ui_move")

    def quick_match_cfg(self, seed: int | None = None) -> dict[str, Any]:
        """Two random legends, a random arena, singles, current CPU difficulty."""
        rng = random.Random(seed)
        ids = rng.sample([r["id"] for r in ROSTER], 2)
        return {
            "roster_ids": ids,
            "p2_is_human": False,
            "tag_control_mode": "1P_CPU",
            "match_mode": "SINGLES",
            "ring_theme": rng.choice(RING_THEMES),
            "grapple_mode": "MASH",
            "ai_difficulty": self.settings_store.settings.ai_difficulty,
        }

    def _activate_home_action(self, act: str) -> None:
        if act == "continue":
            tgt = self.home_ui.continue_target()
            act = tgt["action"] if tgt else "play"
        if act == "wrestlefest":
            self.sfx.play("ui_confirm")
            self.set_mode("wrestlefest")
            return
        if act == "quick_match":
            self.sfx.play("ui_start_match")
            self.launch_match(self.quick_match_cfg())
            return
        if act == "new_universe":
            if self.booking_state.active:
                self.sfx.play("ui_confirm")
                self.modal_confirm = ConfirmDialog(
                    "START A NEW UNIVERSE?",
                    ["Your current universe (champions, rankings, history) will be replaced.",
                     "Rankings and champions are seeded again from your career save."],
                    confirm_label="START NEW",
                    action_id="confirm_new_universe",
                )
                return
            act = "booking"
        if act == "new_career":
            self.sfx.play("ui_confirm")
            self.select_ui.configure_for_mode("CAREER", jump_to_fighters=False)
            self.set_mode("select")
            return
        if act == "play":
            self.sfx.play("ui_confirm")
            self.select_ui.reset_to_setup(jump_to_fighters=False)
            self.set_mode("select")
        elif act == "career":
            self.sfx.play("ui_confirm")
            if self.career_state.active:
                self.career_ui.menu_cursor = 0
                self.set_mode("career")
            else:
                self.select_ui.configure_for_mode("CAREER", jump_to_fighters=False)
                self.set_mode("select")
        elif act == "training":
            self.sfx.play("ui_confirm")
            self.select_ui.configure_for_mode("TRAINING", jump_to_fighters=True)
            self.set_mode("select")
        elif act == "options":
            self.sfx.play("ui_confirm")
            self.open_options("home")
        elif act == "controls":
            self.sfx.play("ui_confirm")
            self.open_controls("home")
        elif act == "tournament":
            self.sfx.play("ui_confirm")
            self.tournament_ui.open()
            self.set_mode("tournament")
        elif act == "ppv_show":
            self.sfx.play("ui_confirm")
            self.ppv_ui.open()
            self.set_mode("ppv_show")
        elif act == "booking":
            self.sfx.play("ui_confirm")
            self.booking_ui.open()
            self.set_mode("booking")
        elif act == "universe_hub":
            self.sfx.play("ui_confirm")
            self.booking_ui.open(view="HUB")
            self.set_mode("booking")
        elif act == "create_legend":
            self.sfx.play("ui_confirm")
            self.set_mode("create_legend")
        elif act == "hall_of_fame":
            self.sfx.play("ui_confirm")
            self.hof_ui.open(0 if self.career_state.active else 1)
            self.push_mode("hall_of_fame")
        elif act == "export_records":
            out_dir = os.path.join(self.save_dir or self.sim.root_dir, "exports")
            try:
                export_records_csv(self.records_store, out_dir)
                export_full_dossier_markdown(
                    self.records_store,
                    career_state=self.career_state,
                    tournament_state=self.tournament_state,
                    ppv_state=self.ppv_state,
                    out_dir=out_dir,
                )
                if getattr(self.sim, "wrestlers", None):
                    export_match_telemetry_json(self.sim, out_dir)
                self.sfx.play("ui_confirm")
                self.flash_notice(f"EXPORTED RECORDS -> {out_dir}", 2.8)
            except OSError as exc:
                self.sfx.play("ui_cancel")
                self.flash_notice(f"EXPORT ERROR: {exc.strerror or type(exc).__name__}", 3.2)
        elif act == "intro":
            self.sfx.play("ui_confirm")
            self.start_opening_scene()
        elif act == "quit":
            self.running = False

    def _apply_booking_action(self, b_act: str, b_cfg: dict[str, Any] | None) -> None:
        if b_act == "move":
            self.sfx.play("ui_move")
        elif b_act == "stay":
            self.sfx.play("ui_confirm")
        elif b_act == "launch" and b_cfg is not None:
            self.sfx.play("ui_start_match")
            self.launch_match(b_cfg)
        elif b_act == "back":
            self.sfx.play("ui_cancel")
            self.set_mode("home")

    def logical_mouse_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        """Map window pixel coords to the 1280x720 logical canvas (handles scaling & letterbox)."""
        pres = self.display_presenter
        rect = getattr(pres, "_last_present_rect", None) if pres is not None else None
        if rect is None or rect.w <= 0 or rect.h <= 0:
            return int(pos[0]), int(pos[1])
        lw, lh = pres.canvas.get_size()
        return int((pos[0] - rect.x) * lw / rect.w), int((pos[1] - rect.y) * lh / rect.h)

    # Menu screens where a right-click acts like ESC / B (back one step).
    _RIGHT_CLICK_BACK_MODES = (
        "select", "career", "tournament", "ppv_show", "booking", "create_legend", "hall_of_fame", "options", "controls",
    )

    def _handle_mouse_event(self, event: pygame.event.Event, pad1=None, pad2=None) -> None:
        mode = self.app_mode
        if mode in ("match", "entrance"):
            return
        is_click = event.type == pygame.MOUSEBUTTONDOWN
        button = int(getattr(event, "button", 0)) if is_click else 0
        if is_click and button in (4, 5):
            return  # legacy wheel buttons; MOUSEWHEEL handles scrolling
        if mode == "intro":
            if is_click:
                self.set_mode("home")
            return
        if self.modal_confirm is not None:
            if is_click and button == 3:
                self.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE, "mod": 0, "unicode": "", "scancode": 0}))
            return
        if is_click and self._input_guard_timer > 0.0:
            return
        if is_click and button == 3:
            if mode in self._RIGHT_CLICK_BACK_MODES:
                self.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE, "mod": 0, "unicode": "", "scancode": 0}), pad1=pad1, pad2=pad2)
            return
        if event.type == pygame.MOUSEWHEEL:
            pos = self.logical_mouse_pos(pygame.mouse.get_pos())
        else:
            pos = self.logical_mouse_pos(event.pos)
        if mode == "home":
            wheel = int(getattr(event, "y", 0)) if event.type == pygame.MOUSEWHEEL else 0
            act = self.home_ui.handle_mouse(event.type, pos, button, wheel)
            if act == "move":
                self.sfx.play("ui_move")
            elif act:
                self._activate_home_action(act)
        elif mode == "booking":
            wheel = int(getattr(event, "y", 0)) if event.type == pygame.MOUSEWHEEL else 0
            b_act, b_cfg = self.booking_ui.handle_mouse(event.type, pos, button, wheel)
            self._apply_booking_action(b_act, b_cfg)

    def handle_focus_change(self, has_focus: bool) -> None:
        self.sim.clock.set_focus(has_focus)
        if not has_focus:
            self.sim.edge_queue.clear()

    def check_controller_disconnect(self, pad_count: int) -> None:
        """Auto-pause cleanly if a previously active gamepad disconnects mid-match."""
        if (
            self.app_mode == "match"
            and not self.sim.match.is_victory
            and not self.pause_ui.active
            and self._prev_pad_count > 0
            and pad_count < self._prev_pad_count
        ):
            self.open_pause_menu(reason="CONTROLLER DISCONNECTED — RECONNECT OR USE KEYBOARD")
        self._prev_pad_count = pad_count

    def handle_event(
        self,
        event: pygame.event.Event,
        pad1=None,
        pad2=None,
        active_now: list | None = None,
        p1=None,
        p2=None,
        p2_human_active: bool = False,
    ) -> None:
        bindings = self.sim.bindings
        INPUT.note_event(event)  # on-screen button prompts follow the last device used

        # Global Alt+Enter display mode toggle (Windowed <-> Borderless Fullscreen)
        if (
            event.type == pygame.KEYDOWN
            and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)
            and bool(getattr(event, "mod", 0) & pygame.KMOD_ALT)
        ):
            s = self.settings_store.settings
            s.display_mode = "BORDERLESS" if s.display_mode == "WINDOWED" else "WINDOWED"
            self.settings_store.apply_to_runtime(sim=self.sim, sfx=self.sfx, presenter=self.display_presenter)
            self.settings_store.save()
            self.sfx.play("ui_move")
            self.flash_notice(f"DISPLAY: {s.display_mode} (ALT+ENTER)", 1.8)
            return

        # Global audio shortcuts always work cleanly and persist to game_settings.json!
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_F8, pygame.K_F9, pygame.K_MINUS, pygame.K_KP_MINUS,
            pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS,
        ):
            if event.key == pygame.K_F8:
                self.sfx.toggle_bgm()
            elif event.key == pygame.K_F9:
                self.sfx.toggle_mute()
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.sfx.adjust_volume(-0.10)
            else:
                self.sfx.adjust_volume(+0.10)
            self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
            return

        # Mouse: hover/click on the home hub and booking desk, right-click = back on menu screens
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            self._handle_mouse_event(event, pad1=pad1, pad2=pad2)
            return

        # Anti-double-input debounce right after screen switches
        if self._input_guard_timer > 0.0 and event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN):
            return

        # 1. Global non-match modal confirmation dialog (e.g. Replace Existing Career Save!)
        if self.modal_confirm is not None:
            res = ""
            if event.type == pygame.KEYDOWN:
                res = self.modal_confirm.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                res = self.modal_confirm.handle_pad_button(bindings.action_for_pad_button(event.button))
            if res == "move":
                self.sfx.play("ui_move")
            elif res == "cancel":
                self.sfx.play("ui_cancel")
                self.modal_confirm = None
                self._input_guard_timer = 0.14
            elif res == "confirm":
                aid = self.modal_confirm.action_id
                payload = self.modal_confirm.payload
                self.modal_confirm = None
                self._input_guard_timer = 0.14
                if aid == "confirm_new_career" and isinstance(payload, dict):
                    self.sfx.play("ui_start_match")
                    self._commit_new_career(payload)
                elif aid == "confirm_new_universe":
                    self.sfx.play("ui_start_match")
                    self.booking_state.new_universe(self.career_state)
                    self.booking_ui.open()
                    self.set_mode("booking")
                elif aid == "confirm_restore_career_backup":
                    if self.career_state.restore_backup():
                        self.sfx.play("ui_confirm")
                        self.flash_notice("RESTORED PREVIOUS CAREER BACKUP (.bak)!", 2.8)
                        self.career_ui.menu_cursor = 0
                    else:
                        self.sfx.play("ui_cancel")
                        self.flash_notice("BACKUP RESTORE FAILED!", 2.8)
            return

        # 1b. WrestleFest-Style Arcade Opening Scene (instant skip on any key or controller button)
        if self.app_mode == "intro":
            skipped = False
            if event.type == pygame.KEYDOWN:
                skipped = self.opening_ui.handle_key(event.key, sfx=self.sfx)
            elif event.type == pygame.JOYBUTTONDOWN:
                skipped = self.opening_ui.handle_pad_button(
                    bindings.action_for_pad_button(event.button), sfx=self.sfx
                )
            if skipped:
                self.set_mode("home")
            return

        # 2. Home Screen
        if self.app_mode == "home":
            act = ""
            if event.type == pygame.KEYDOWN:
                act = self.home_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                act = self.home_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            if act == "move":
                self.sfx.play("ui_move")
            elif act:
                self._activate_home_action(act)
            return

        # 3. Options Screen (standalone from Home/Select)
        if self.app_mode == "options":
            res = ""
            if event.type == pygame.KEYDOWN:
                res = self.options_ui.handle_key(event.key, sim=self.sim, sfx=self.sfx)
            elif event.type == pygame.JOYBUTTONDOWN:
                res = self.options_ui.handle_pad_button(bindings.action_for_pad_button(event.button), sim=self.sim, sfx=self.sfx)
            if res == "move" or res == "changed":
                self.sfx.play("ui_move")
            elif res == "controls":
                self.sfx.play("ui_confirm")
                self.open_controls("options")
            elif res == "back":
                self.sfx.play("ui_cancel")
                self.pop_mode("home")
            return

        # 4. Controls Guide & Interactive Remapper Screen (standalone from Home/Options)
        if self.app_mode == "controls":
            res = ""
            if event.type == pygame.KEYDOWN:
                res = self.controls_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                if self.controls_ui.capturing:
                    res = self.controls_ui.handle_raw_pad_button(event.button)
                else:
                    res = self.controls_ui.handle_pad_button(bindings.action_for_pad_button(event.button), raw_button=event.button)
            if res in ("move", "changed"):
                self.sfx.play("ui_move")
            elif res == "back":
                self.sfx.play("ui_cancel")
                self.pop_mode("home")
            return

        # 5. Match Setup & Roster Selection Screen
        if self.app_mode == "select":
            if self.select_ui.rules_modal.active:
                r_res = ""
                if event.type == pygame.KEYDOWN:
                    r_res = self.select_ui.rules_modal.handle_key(event.key)
                elif event.type == pygame.JOYBUTTONDOWN:
                    r_res = self.select_ui.rules_modal.handle_pad_button(bindings.action_for_pad_button(event.button))
                if r_res in ("move", "changed"):
                    self.sfx.play("ui_move")
                elif r_res == "close":
                    self.sfx.play("ui_confirm")
                return
            if event.type == pygame.JOYBUTTONDOWN:
                act_pad = bindings.action_for_pad_button(event.button)
                if act_pad in ("A", "START"):
                    res = self.select_ui.confirm()
                    if res is not None:
                        self.sfx.play("ui_start_match")
                        self.launch_match(res)
                    else:
                        self.sfx.play("ui_confirm")
                elif act_pad in ("B", "BACK"):
                    if self.select_ui.cancel():
                        self.sfx.play("ui_cancel")
                    else:
                        self.sfx.play("ui_cancel")
                        self.set_mode("home")
                elif act_pad == "X":
                    self.select_ui.cycle_match_mode()
                    self.sfx.play("ui_move")
                elif act_pad == "Y":
                    self.select_ui.cycle_ring_theme()
                    self.sfx.play("ui_move")
                elif act_pad == "RING":
                    self.select_ui.cycle_grapple_mode()
                    self.sfx.play("ui_move")
                elif act_pad == "FIN" and not self.select_ui.is_career and not self.select_ui.is_royal_rumble and self.select_ui.match_mode != "TRAINING":
                    self.select_ui.toggle_custom_rules()
                    self.sfx.play("ui_confirm")
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.select_ui.cancel():
                        self.sfx.play("ui_cancel")
                    else:
                        self.sfx.play("ui_cancel")
                        self.set_mode("home")
                elif event.key == pygame.K_u and not self.select_ui.is_career and not self.select_ui.is_royal_rumble and self.select_ui.match_mode != "TRAINING":
                    self.select_ui.toggle_custom_rules()
                    self.sfx.play("ui_confirm")
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    if self.select_ui.navigate(-1, 0):
                        self.sfx.play("ui_move")
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    if self.select_ui.navigate(+1, 0):
                        self.sfx.play("ui_move")
                elif event.key in (pygame.K_UP, pygame.K_w):
                    if self.select_ui.navigate(0, -1):
                        self.sfx.play("ui_move")
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    if self.select_ui.navigate(0, +1):
                        self.sfx.play("ui_move")
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
                    res = self.select_ui.confirm()
                    if res is not None:
                        self.sfx.play("ui_start_match")
                        self.launch_match(res)
                    else:
                        self.sfx.play("ui_confirm")
                elif event.key in (pygame.K_BACKSPACE, pygame.K_x):
                    if self.select_ui.cancel():
                        self.sfx.play("ui_cancel")
                    else:
                        self.sfx.play("ui_cancel")
                        self.set_mode("home")
                elif event.key == pygame.K_m:
                    self.select_ui.cycle_match_mode()
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_r:
                    self.select_ui.cycle_ring_theme()
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_TAB:
                    self.select_ui.cycle_player_mode()
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_g:
                    self.select_ui.cycle_grapple_mode()
                    self.sfx.play("ui_move")
            return

        # 6. Career Ladder Hub Screen
        if self.app_mode == "career":
            if event.type == pygame.JOYBUTTONDOWN:
                act_pad = bindings.action_for_pad_button(event.button)
                if act_pad in ("A", "START"):
                    action_c, cfg_c = self.career_ui.activate()
                    if action_c == "launch" and cfg_c is not None:
                        self.sfx.play("ui_start_match")
                        self.launch_match(cfg_c)
                    elif action_c == "back":
                        self.sfx.play("ui_cancel")
                        self.set_mode("home")
                    else:
                        self.sfx.play("ui_confirm")
                elif act_pad in ("B", "BACK"):
                    self.sfx.play("ui_cancel")
                    self.set_mode("home")
                elif act_pad == "X":
                    self.career_state.switch_ladder()
                    self.sfx.play("ui_move")
                elif act_pad == "Y":
                    if self.career_state.active_ladder == "TAG":
                        self.career_state.cycle_tag_partner(+1)
                    else:
                        self.career_state.switch_ladder()
                    self.sfx.play("ui_move")
                elif act_pad == "RING":
                    self.career_state.toggle_tag_coop_mode()
                    self.sfx.play("ui_move")
                elif act_pad == "FIN":
                    self.hof_ui.open(0)
                    self.push_mode("hall_of_fame")
                    self.sfx.play("ui_confirm")
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self.sfx.play("ui_cancel")
                    self.set_mode("home")
                elif event.key in (pygame.K_UP, pygame.K_w):
                    self.career_ui.move_cursor(-1)
                    self.sfx.play("ui_move")
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.career_ui.move_cursor(+1)
                    self.sfx.play("ui_move")
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    if self.career_ui.handle_horizontal(-1):
                        self.sfx.play("ui_move")
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    if self.career_ui.handle_horizontal(+1):
                        self.sfx.play("ui_move")
                elif event.key == pygame.K_p:
                    self.career_state.cycle_tag_partner(+1)
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_t:
                    self.career_state.toggle_tag_coop_mode()
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_q:
                    pr = self.career_ui.cycle_promo_choice(+1)
                    self.flash_notice(f"PROMO READY: {pr['label']} — {pr['desc']}", 2.2)
                    self.sfx.play("ui_move")
                elif event.key == pygame.K_e:
                    ok_p, msg_p = self.career_ui.execute_selected_promo()
                    self.flash_notice(msg_p, 2.6)
                    self.sfx.play("ui_confirm" if ok_p else "ui_cancel")
                elif event.key == pygame.K_m:
                    ok_m, msg_m = self.career_state.cycle_or_hire_manager(+1)
                    self.flash_notice(msg_m, 2.6)
                    self.sfx.play("ui_confirm" if ok_m else "ui_move")
                elif event.key == pygame.K_h:
                    self.hof_ui.open(0)
                    self.push_mode("hall_of_fame")
                    self.sfx.play("ui_confirm")
                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    slot_n = event.key - pygame.K_1
                    loaded = self.career_state.switch_slot(slot_n)
                    self.sfx.play("ui_move")
                    if not loaded:
                        self.flash_notice(f"CAREER SLOT {slot_n + 1} IS EMPTY — CHOOSE YOUR SUPERSTAR!", 2.4)
                        self.select_ui.configure_for_mode("CAREER", jump_to_fighters=False)
                        self.set_mode("select")
                    else:
                        self.flash_notice(f"LOADED CAREER SLOT {slot_n + 1}: {self.career_state.player_entry['name']}", 2.2)
                elif event.key == pygame.K_r and self.career_state.has_backup():
                    self.modal_confirm = ConfirmDialog(
                        title="RESTORE CAREER BACKUP (.bak)?",
                        lines=[
                            "Restore your previous Career save from the automatic .bak backup?",
                            "Your current active Career save will be replaced by the backup.",
                        ],
                        confirm_label="RESTORE BACKUP",
                        cancel_label="CANCEL",
                        action_id="confirm_restore_career_backup",
                        danger=True,
                        default_confirm=False,
                    )
                    self.sfx.play("ui_confirm")
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
                    action_c, cfg_c = self.career_ui.activate()
                    if action_c == "launch" and cfg_c is not None:
                        self.sfx.play("ui_start_match")
                        self.launch_match(cfg_c)
                    elif action_c == "back":
                        self.sfx.play("ui_cancel")
                        self.set_mode("home")
                    else:
                        self.sfx.play("ui_confirm")
            return

        # 6b. RC4 King of the Ring Tournament Hub Screen
        if self.app_mode == "tournament":
            t_act, t_cfg = "", None
            if event.type == pygame.KEYDOWN:
                t_act, t_cfg = self.tournament_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                t_act, t_cfg = self.tournament_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            if t_act == "move":
                self.sfx.play("ui_move")
            elif t_act == "stay":
                self.sfx.play("ui_confirm")
            elif t_act == "launch" and t_cfg is not None:
                self.sfx.play("ui_start_match")
                self.launch_match(t_cfg)
            elif t_act == "back":
                self.sfx.play("ui_cancel")
                self.set_mode("home")
            return

        # 6c. RC4 Book-Your-Own-PPV Show Card Screen
        if self.app_mode == "ppv_show":
            p_act, p_cfg = "", None
            if event.type == pygame.KEYDOWN:
                p_act, p_cfg = self.ppv_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                p_act, p_cfg = self.ppv_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            if p_act == "move":
                self.sfx.play("ui_move")
            elif p_act == "stay":
                self.sfx.play("ui_confirm")
            elif p_act == "launch" and p_cfg is not None:
                self.sfx.play("ui_start_match")
                self.launch_match(p_cfg)
            elif p_act == "back":
                self.sfx.play("ui_cancel")
                self.set_mode("home")
            return

        # 6c-2. Universe Booking Desk Screen
        if self.app_mode == "booking":
            b_act, b_cfg = "", None
            if event.type == pygame.KEYDOWN:
                b_act, b_cfg = self.booking_ui.handle_key(event.key, unicode_ch=str(getattr(event, "unicode", "")))
            elif event.type == pygame.JOYBUTTONDOWN:
                b_act, b_cfg = self.booking_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            self._apply_booking_action(b_act, b_cfg)
            return

        # 6d. RC6 Create-a-Legend Studio Screen
        if self.app_mode == "create_legend":
            c_act, c_cfg = "", None
            if event.type == pygame.KEYDOWN:
                c_act, c_cfg = self.create_legend_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                c_act, c_cfg = self.create_legend_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            if c_act == "move":
                self.sfx.play("ui_move")
            elif c_act == "stay":
                self.sfx.play("ui_confirm")
            elif c_act == "launch" and c_cfg is not None:
                # Cache custom recolored portrait into portraits map for HUD & Match Card!
                s_act = self.create_legend_ui.active_slot
                raw_bp = self.portraits.get(s_act["base_id"])
                if raw_bp is not None:
                    self.portraits[s_act["id"]] = recolor_gear_surface(raw_bp, s_act["palette_key"])
                self.sfx.play("ui_start_match")
                self.launch_match(c_cfg)
            elif c_act == "back":
                self.sfx.play("ui_cancel")
                self.set_mode("home")
            return

        # 6e. Sprint 3 In-Game Hall of Fame & Career Dossier Viewer
        if self.app_mode == "hall_of_fame":
            h_act = ""
            if event.type == pygame.KEYDOWN:
                h_act = self.hof_ui.handle_key(event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                h_act = self.hof_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
            if h_act == "move":
                self.sfx.play("ui_move")
            elif h_act == "back":
                self.sfx.play("ui_cancel")
                self.pop_mode("home")
            return

        # 7. M3 Pre-Match Card & Entrance Sequence (skippable cleanly!)
        if self.app_mode == "entrance" and self.entrance_seq is not None:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
                    self.entrance_seq.advance_or_skip(full_skip=False, sfx=self.sfx)
                elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self.entrance_seq.advance_or_skip(full_skip=True, sfx=self.sfx)
            elif event.type == pygame.JOYBUTTONDOWN:
                act_pad = bindings.action_for_pad_button(event.button)
                if act_pad in ("A", "B"):
                    self.entrance_seq.advance_or_skip(full_skip=False, sfx=self.sfx)
                elif act_pad in ("START", "BACK"):
                    self.entrance_seq.advance_or_skip(full_skip=True, sfx=self.sfx)
            if self.entrance_seq.finished:
                self.entrance_seq.complete_to_bell(self.sfx)
                self.app_mode = "match"
                self._input_guard_timer = 0.14
            return

        # 8. Active Match / Post-Match / Pause Menu
        if self.app_mode == "match" and p1 is not None:
            # 8a. Pause Menu active -> intercepts ALL match inputs cleanly!
            if self.pause_ui.active:
                res = ""
                if event.type == pygame.KEYDOWN:
                    res = self.pause_ui.handle_key(event.key, sim=self.sim, sfx=self.sfx, exit_target_label=self._exit_target_label())
                elif event.type == pygame.JOYBUTTONDOWN:
                    act_pad = bindings.action_for_pad_button(event.button)
                    res = self.pause_ui.handle_pad_button(
                        act_pad, sim=self.sim, sfx=self.sfx, exit_target_label=self._exit_target_label(),
                        raw_button=event.button,
                    )
                if res:
                    self._handle_pause_result(res)
                return

            # 8b. M4 Post-Match Results Panel active (after victory celebration!)
            if self.sim.match.is_victory and self.results_ui is not None and self.results_ui.visible:
                act_r = ""
                if event.type == pygame.KEYDOWN:
                    act_r = self.results_ui.handle_key(event.key)
                elif event.type == pygame.JOYBUTTONDOWN:
                    act_r = self.results_ui.handle_pad_button(bindings.action_for_pad_button(event.button))
                if act_r == "move":
                    self.sfx.play("ui_move")
                elif act_r == "rematch":
                    self.sfx.play("ui_start_match")
                    self._launch_rematch()
                elif act_r == "next_gauntlet":
                    self.sfx.play("ui_start_match")
                    self.sim.gauntlet_streak += 1
                    self.launch_match(self.sim.rematch_cfg(keep_streak=True), keep_streak=True)
                elif act_r == "career":
                    self.sfx.play("ui_confirm")
                    self.return_from_match("career")
                elif act_r == "tournament":
                    self.sfx.play("ui_confirm")
                    self.return_from_match("tournament")
                elif act_r == "ppv_show":
                    self.sfx.play("ui_confirm")
                    self.return_from_match("ppv_show")
                elif act_r == "booking":
                    self.sfx.play("ui_confirm")
                    self.return_from_match("booking")
                elif act_r == "setup":
                    self.sfx.play("ui_confirm")
                    self.return_from_match("select")
                elif act_r == "home":
                    self.sfx.play("ui_cancel")
                    self.return_from_match("home")
                return

            # 8c. Rumble Early-Elimination Menu
            if self.sim.rumble.p1_eliminated_menu:
                if event.type == pygame.JOYBUTTONDOWN:
                    act_pad = bindings.action_for_pad_button(event.button)
                    if act_pad in ("A", "START"):
                        self.sfx.play("ui_confirm")
                        self.sim.handle_rumble_elim_menu(self.sim.rumble.menu_cursor, self.sfx, on_loading=self.on_loading)
                    elif act_pad == "B":
                        self.sfx.play("ui_cancel")
                        self.sim.handle_rumble_elim_menu(1, self.sfx, on_loading=self.on_loading)
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.sim.rumble.menu_cursor = (self.sim.rumble.menu_cursor - 1) % 3
                        self.sfx.play("ui_move")
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.sim.rumble.menu_cursor = (self.sim.rumble.menu_cursor + 1) % 3
                        self.sfx.play("ui_move")
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
                        self.sfx.play("ui_confirm")
                        self.sim.handle_rumble_elim_menu(self.sim.rumble.menu_cursor, self.sfx, on_loading=self.on_loading)
                    elif event.key == pygame.K_ESCAPE:
                        self.sfx.play("ui_cancel")
                        self.return_from_match("select")
                return

            # 8d. Active Match Gamepad Input
            if event.type == pygame.JOYBUTTONDOWN:
                act_pad = bindings.action_for_pad_button(event.button)
                if self.sim.rumble.active and not self.sim.rumble.player_entered and not self.sim.rumble.spectating and act_pad == "FIN":
                    self.sim.fast_forward_to_player_entry(self.sfx)
                    return
                if act_pad in ("START", "BACK"):
                    if self.sim.match.is_victory:
                        # Before results panel appears, allow skipping straight to results or returning
                        if self.results_ui is not None:
                            self.results_ui.force_show()
                        elif act_pad == "BACK":
                            self.sfx.play("ui_cancel")
                            self.return_from_match("auto")
                        elif self.sim.career_meta is not None:
                            self.sfx.play("ui_confirm")
                            self.return_from_match("career")
                        elif self.sim.match_mode == "GAUNTLET" and self.sim.match.winner is p1:
                            self.sim.gauntlet_streak += 1
                            self.launch_match(self.sim.rematch_cfg(keep_streak=True), keep_streak=True)
                        else:
                            self.launch_match(self.sim.rematch_cfg())
                    else:
                        # SAFE PAUSE: Start or Back during an active match NEVER insta-restarts or exits!
                        self.open_pause_menu()
                    return

                from sim_core import read_gamepad_axes_clean
                is_p1_pad = pad1 is not None and event.instance_id == pad1.get_instance_id()
                is_p2_pad = pad2 is not None and event.instance_id == pad2.get_instance_id()
                pl_tag = "P1" if is_p1_pad else ("P2" if is_p2_pad else "")
                src_pad = pad1 if is_p1_pad else (pad2 if is_p2_pad else None)
                if pl_tag and src_pad is not None:
                    sx, sy, _ = read_gamepad_axes_clean(src_pad, deadzone=bindings.deadzone)
                    if act_pad in ("A", "B", "Y", "X", "RING", "FIN", "TAUNT", "TARGET"):
                        self.sim.push_edge(pl_tag, act_pad, sx, sy)
                return

            # 8e. Active Match Keyboard Input
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_PAUSE):
                    if self.sim.match.is_victory:
                        if self.results_ui is not None:
                            self.results_ui.force_show()
                        else:
                            self.sfx.play("ui_cancel")
                            self.return_from_match("auto")
                    else:
                        # SAFE PAUSE: P or ESC opens Pause Menu (zero accidental exits!)
                        self.open_pause_menu()
                    return
                if event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.sim.match.is_victory:
                    if self.results_ui is not None:
                        self.results_ui.force_show()
                    elif self.sim.career_meta is not None:
                        self.sfx.play("ui_confirm")
                        self.return_from_match("career")
                    return
                if event.key == pygame.K_F1:
                    self.sim.debug_collision = not self.sim.debug_collision
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner("COLLISION DEBUG OVERLAY ON (F1)" if self.sim.debug_collision else "COLLISION DEBUG OVERLAY OFF", 0.9)
                elif event.key == pygame.K_F5:
                    self.sim.cycle_ai_difficulty(self.sfx)
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif event.key == pygame.K_F6:
                    self.sim.reduced_motion = not self.sim.reduced_motion
                    self.sim.crowd_fx.reduced_motion = self.sim.reduced_motion
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner("REDUCED MOTION ON (F6)" if self.sim.reduced_motion else "REDUCED MOTION OFF", 0.95)
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif event.key == pygame.K_F7:
                    self.sim.effects_enabled = not self.sim.effects_enabled
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner("IMPACT FX ON (F7)" if self.sim.effects_enabled else "IMPACT FX OFF — RAW READABILITY (F7)", 0.95)
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif event.key == pygame.K_F12:
                    cur_i = RING_THEMES.index(self.sim.ring_theme) if self.sim.ring_theme in RING_THEMES else 0
                    self.sim.ring_theme = RING_THEMES[(cur_i + 1) % len(RING_THEMES)]
                    self.sim.ring.set_theme(self.sim.ring_theme)
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner(f"RING ARENA: {self.sim.ring_theme} (F12)", 1.05)
                elif event.key == pygame.K_F10:
                    self.sim.camera_mode = "WIDE" if self.sim.camera_mode == "ARCADE" else "ARCADE"
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner(
                        "CAMERA: ARCADE ZOOM (F10)" if self.sim.camera_mode == "ARCADE" else "CAMERA: WIDE CLASSIC (F10)",
                        0.95,
                    )
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif event.key == pygame.K_F11:
                    self.sim.hud_mode = "ALL" if self.sim.hud_mode == "CLASSIC" else "CLASSIC"
                    self.sfx.play("ui_move")
                    self.sim.match.flash_banner(
                        "HUD: CLASSIC RUMBLE (F11)" if self.sim.hud_mode == "CLASSIC" else "HUD: ALL FIGHTERS STRIP (F11)",
                        0.95,
                    )
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif event.key == pygame.K_h:
                    self.sim.show_hints = not self.sim.show_hints
                    self.sfx.play("ui_move")
                    self.settings_store.sync_from_runtime(sim=self.sim, sfx=self.sfx, save=True)
                elif self.sim.match_mode == "TRAINING" and event.key == pygame.K_F2:
                    self.sim.cycle_training_dummy(self.sfx)
                elif self.sim.match_mode == "TRAINING" and event.key == pygame.K_F3:
                    self.sim.reset_training_positions(self.sfx)
                elif self.sim.match_mode == "TRAINING" and event.key == pygame.K_F4:
                    p1.momentum = 100.0
                    self.sfx.play("finisher_ready")
                    self.sim.match.flash_banner("FINISHER MOMENTUM 100%!", 0.9)
                elif self.sim.match_mode == "TRAINING" and event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                    tier_idx = event.key - pygame.K_1
                    self.sim.set_training_damage_tier(tier_idx, self.sfx)
                elif self.sim.match_mode == "TRAINING" and event.key == pygame.K_5:
                    self.sim.trigger_training_pin_drill(self.sfx)
                elif event.key == pygame.K_f and self.sim.rumble.active and not self.sim.rumble.player_entered and not self.sim.rumble.spectating:
                    self.sim.fast_forward_to_player_entry(self.sfx)
                elif event.key == pygame.K_r and self.sim.match.is_victory:
                    # R only rematches AFTER a finished match (never accidentally mid-match!)
                    if self.sim.match_mode == "GAUNTLET" and self.sim.match.winner is p1:
                        self.sim.gauntlet_streak += 1
                        self.launch_match(self.sim.rematch_cfg(keep_streak=True), keep_streak=True)
                    else:
                        self._launch_rematch()
                elif event.key == pygame.K_TAB:
                    act_list = active_now or []
                    if (len(act_list) >= 3 or self.sim.rumble.active) and self.sim.match_mode != "TAG TEAM":
                        self.sim.push_edge("P1", "TARGET", 0.0, 0.0)
                    elif self.sim.match_mode not in ("TAG TEAM", "ROYAL RUMBLE"):
                        self.sim.p2_is_human = not self.sim.p2_is_human
                else:
                    keys_now = pygame.key.get_pressed()
                    kx = float(
                        (1 if keys_now[pygame.K_d] or (not p2_human_active and keys_now[pygame.K_RIGHT]) else 0)
                        - (1 if keys_now[pygame.K_a] or (not p2_human_active and keys_now[pygame.K_LEFT]) else 0)
                    )
                    ky = float(
                        (1 if keys_now[pygame.K_s] or (not p2_human_active and keys_now[pygame.K_DOWN]) else 0)
                        - (1 if keys_now[pygame.K_w] or (not p2_human_active and keys_now[pygame.K_UP]) else 0)
                    )
                    act1 = bindings.action_for_p1_key(event.key)
                    if act1:
                        self.sim.push_edge("P1", act1, kx, ky)
                    elif self.sim.p2_is_human and p2 is not None and p2.control == "P2":
                        act2 = bindings.action_for_p2_key(event.key)
                        if act2:
                            p2x = float((1 if keys_now[pygame.K_RIGHT] else 0) - (1 if keys_now[pygame.K_LEFT] else 0))
                            p2y = float((1 if keys_now[pygame.K_DOWN] else 0) - (1 if keys_now[pygame.K_UP] else 0))
                            self.sim.push_edge("P2", act2, p2x, p2y)

    def tick_ui(self, dt: float, pad1=None, pad2=None) -> None:
        """Advance menu animations, pad stick cooldowns, entrance timer, and victory results."""
        if self._input_guard_timer > 0.0:
            self._input_guard_timer = max(0.0, self._input_guard_timer - dt)
        if self._toast_timer > 0.0:
            self._toast_timer = max(0.0, self._toast_timer - dt)

        if self.modal_confirm is not None:
            self.modal_confirm.update(dt, pad1, sfx=self.sfx)
            return

        if self.app_mode == "intro":
            if not self.sim.clock.focus_lost:
                self.opening_ui.update(dt, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "home":
            self.home_ui.update(dt, pad1, pad2, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "options":
            self.options_ui.update(dt, pad1, sim=self.sim, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "controls":
            self.controls_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "select":
            self.select_ui.update(dt, pad1, pad2, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "career":
            self.career_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "tournament":
            self.tournament_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "ppv_show":
            self.ppv_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "booking":
            self.booking_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "create_legend":
            self.create_legend_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "hall_of_fame":
            self.hof_ui.update(dt, pad1, sfx=self.sfx)
            self.sfx.update(dt, crowd_excitement=0.0, duck_bgm=False)
        elif self.app_mode == "entrance" and self.entrance_seq is not None:
            if not self.sim.clock.focus_lost:
                self.entrance_seq.update(dt, self.sfx)
                self.sfx.update(dt, crowd_excitement=self.entrance_seq.crowd_excitement, duck_bgm=False)
                if self.entrance_seq.finished:
                    self.entrance_seq.complete_to_bell(self.sfx)
                    self.app_mode = "match"
                    self._input_guard_timer = 0.14
        elif self.app_mode == "match":
            if self.pause_ui.active:
                self.pause_ui.update(dt, pad1, pad2, sim=self.sim, sfx=self.sfx)
            elif self.sim.match.is_victory and self.results_ui is not None:
                self.results_ui.update(dt, pad1, sfx=self.sfx)

    def check_victory_presentation(self, p1) -> dict[str, Any] | None:
        """Commit career / KOTR / PPV / Hall of Fame results ONCE and arm the post-match PPV results panel."""
        if not self.sim.match.is_victory:
            return None
        # Compute authoritative 5-Star Match Rating once if not yet calculated
        if getattr(self.sim, "last_match_rating", None) is None:
            is_title = bool(self.event_ctx.is_title_match) if self.event_ctx is not None else False
            self.sim.last_match_rating = compute_match_rating(
                self.sim.telemetry,
                self.sim.match_elapsed,
                match_mode=self.sim.match_mode,
                finish_reason=self.sim.telemetry.finish_reason,
                is_title_match=is_title,
                participants=max(2, len(getattr(self.sim, "wrestlers", []))),
            )
            if getattr(self.sim, "sim_style", "classic") == "sim3d":
                # 3D sim style: the star rating rewards a match that builds (sim_rating.py).
                import dataclasses
                import sim_rating
                from match_rating import grade_for_stars
                sr = getattr(self.sim.match, "sim_rating", None) or sim_rating.rate(
                    getattr(self.sim.match, "sim_log", []), self.sim.match_elapsed)
                self.sim.match.sim_rating = sr
                try:
                    self.sim.last_match_rating = dataclasses.replace(
                        self.sim.last_match_rating, stars=sr.stars, grade=grade_for_stars(sr.stars))
                except Exception:
                    pass
        rating = self.sim.last_match_rating
        winner = self.sim.match.winner
        if not self.records_match_recorded and rating is not None:
            self.records_match_recorded = True
            self.records_store.record_match(
                roster_ids=[w.roster_id for w in self.sim.wrestlers],
                winner_name=winner.name if winner is not None else "DRAW",
                match_mode=self.sim.match_mode,
                ring_theme=self.sim.ring_theme,
                rating=rating,
            )

        res_c = self.record_career_once_if_needed(p1)
        self._record_tournament_once_if_needed(p1, rating)
        self._record_ppv_once_if_needed(rating)
        self._record_booking_once_if_needed(rating)

        if self.results_ui is not None and not self.results_ui.armed:
            self.results_ui.arm_victory(self.sim, ctx=self.event_ctx)
            if hasattr(self.sim, "crowd_fx"):
                self.sim.crowd_fx.trigger_pop(1.0)
        return res_c

    def _record_tournament_once_if_needed(self, p1, rating) -> dict[str, Any] | None:
        t_meta = getattr(self.sim, "tournament_meta", None)
        if t_meta is not None and self.sim.match.is_victory and not self.tournament_match_recorded:
            self.tournament_match_recorded = True
            won = bool(self.sim.match.winner is p1)
            res_t = self.tournament_state.record_player_match_result(
                player_won=won,
                finish_reason=self.sim.telemetry.finish_reason,
                stars=rating.stars if rating is not None else 3.5,
                player_end_damage=float(getattr(p1, "damage", 0.0)),
            )
            self.last_tournament_outcome = res_t
            if res_t.get("crowned"):
                self.records_store.record_kotr_crown(self.tournament_state.player_id)
                self.sim.match.flash_banner(f"ALL HAIL THE KING!!  {p1.name} WINS KING OF THE RING!!", 99.0)
            return res_t
        return None

    def _record_booking_once_if_needed(self, rating) -> dict[str, Any] | None:
        b_meta = getattr(self.sim, "booking_meta", None)
        if b_meta is not None and self.sim.match.is_victory and not self.booking_match_recorded:
            self.booking_match_recorded = True
            w = self.sim.match.winner
            res_b = self.booking_state.record_result(
                slot_idx=int(b_meta.get("slot_idx", 0)),
                winner_id=w.roster_id if w is not None else "",
                finish_reason=self.sim.telemetry.finish_reason,
                stars=rating.stars if rating is not None else 3.0,
                moment=rating.moment_of_match if rating is not None else "",
                meta=b_meta,
            )
            if res_b.get("title_change"):
                self.sim.match.flash_banner(self.booking_state.last_banner, 99.0)
            if self.booking_state.last_save_error:
                self.flash_notice(f"BOOKING SAVE ERROR: {self.booking_state.last_save_error}", 5.0)
            return res_b
        return None

    def _record_ppv_once_if_needed(self, rating) -> dict[str, Any] | None:
        p_meta = getattr(self.sim, "ppv_meta", None)
        if p_meta is not None and self.sim.match.is_victory and not self.ppv_match_recorded:
            self.ppv_match_recorded = True
            slot_idx = int(p_meta.get("slot_idx", 0))
            w = self.sim.match.winner
            if w is not None and self.sim.match_mode == "TAG TEAM":
                mates = [x.name for x in self.sim.wrestlers if x.team_id == w.team_id]
                w_name = " & ".join(mates)
                w_id = w.roster_id
            elif w is not None:
                w_name = w.name
                w_id = w.roster_id
            else:
                w_name = "DRAW"
                w_id = ""
            res_p = self.ppv_state.record_slot_result(
                slot_idx=slot_idx,
                winner_id=w_id,
                winner_name=w_name,
                finish_reason=self.sim.telemetry.finish_reason,
                stars=rating.stars if rating is not None else 3.5,
                moment=rating.moment_of_match if rating is not None else "",
            )
            if self.ppv_state.all_completed:
                self.records_store.record_ppv_rating(self.ppv_state.show_rating_stars())
            return res_p
        return None

    def record_career_once_if_needed(self, p1) -> dict[str, Any] | None:
        """Authoritatively commit career progression ONCE on match victory and surface any save error."""
        if self.sim.career_meta is not None and self.sim.match.is_victory and not self.career_match_recorded:
            self.career_match_recorded = True
            winner = self.sim.match.winner
            is_draw = (winner is None)
            p_won = bool(
                (not is_draw)
                and (
                    winner is p1
                    or (self.sim.match_mode == "TAG TEAM" and p1 is not None and winner.team_id == p1.team_id)
                )
            )
            rating = getattr(self.sim, "last_match_rating", None)
            res_c = self.career_state.record_match_result(
                player_won=p_won,
                career_meta=self.sim.career_meta,
                finish_reason=self.sim.telemetry.finish_reason,
                match_stars=rating.stars if rating is not None else 0.0,
                match_moment=rating.moment_of_match if rating is not None else "",
                is_draw=is_draw,
            )
            self.last_career_outcome = res_c
            if self.career_state.last_save_error:
                self.flash_notice(f"CAREER SAVE ERROR: {self.career_state.last_save_error}", 5.0)
            if res_c.get("triple_crown"):
                self.sim.match.flash_banner(f"TRIPLE CROWN CHAMPION!!  {p1.name} HOLDS ALL 3 WWF BELTS!!", 99.0)
            elif res_c["double_champion"]:
                self.sim.match.flash_banner(f"DOUBLE CHAMPION!!  {p1.name} HOLDS BOTH WWF BELTS!!", 99.0)
            elif res_c["crowned_champion"]:
                self.sim.match.flash_banner(res_c["message"], 99.0)
            elif res_c["defense_won"] or res_c.get("retained_on_draw"):
                self.sim.match.flash_banner(res_c["message"], 99.0)
            return res_c
        return None
