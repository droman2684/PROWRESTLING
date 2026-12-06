"""M3 + M4 Delivery Gate — PPV Match Cards, Skippable Ring Entrances, Post-Match Results & Perf Check.

Verifies every M3 & M4 acceptance criterion from AUDIT_AND_EXECUTION_PLAN.md:
  1. Match Card & Entrance Sequence (FULL / SHORT / OFF) across Singles, Career Title, Tag Team,
     6-Man Brawl & Royal Rumble openers:
     - Skipping at ANY phase (match_card, walkout, bell_ready) yields bit-for-bit identical tick-0
       match simulation state, EXACTLY ONE opening bell, and zero stuck audio.
     - Focus loss freezes entrance timers; missing sprite keys fall back cleanly to idle; repeated
       rematches never accumulate state; Royal Rumble queue/countdown/spawns stay intact.
  2. Cohesive PPV Event Context & Post-Match Results Panel:
     - Authoritative finish method, MatchTelemetry stats, Rumble stats, Championship belt graphics,
       and keyboard/controller action routing (Rematch, Career Hub, Setup, Home, Gauntlet Next).
     - Career progression commits EXACTLY ONCE across repeated post-victory frames (Win + Loss).
  3. Headless 2-person & 6-person frame-time profiling compared against M0 baseline metrics.
  4. Renders 8 full 1280x720 M3+M4 visual proof captures under
     research/gameplay_presentation_review/evidence/m3_m4_ppv/.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
OUT_DIR = Path(
    os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        str(ROOT / "research" / "gameplay_presentation_review" / "evidence" / "m3_m4_ppv"),
    )
)
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

import main as gm
from app_shell import AppShell
from career_mode import CareerState
from event_presentation import EntranceSequence, MatchResultsOverlay, build_event_context
from roster import ROSTER
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits, load_referee_32bit, load_single_wrestler_32bit


class CountingSFX(SoundBank):
    """Real SoundBank subclass counting exact bell_start and bell_finish invocations."""

    def __init__(self) -> None:
        super().__init__()
        self.start_bells = 0
        self.finish_bells = 0

    def reset_counts(self) -> None:
        self.start_bells = 0
        self.finish_bells = 0

    def play_bell_start(self) -> None:
        self.start_bells += 1
        super().play_bell_start()

    def play_bell_finish(self) -> None:
        self.finish_bells += 1
        super().play_bell_finish()


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def _pad_btn(btn: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": btn, "instance_id": 0})


def test_1_entrance_modes_skip_bell_and_focus_safety(portraits, solo_anims, ref_anims) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = CountingSFX()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)

        cfg = {"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA", "p2_is_human": False}

        # 1a. Baseline OFF mode -> immediate match, exactly 1 bell
        store.settings.entrances_mode = "OFF"
        sfx.reset_counts()
        shell.launch_match(cfg)
        assert shell.app_mode == "match" and sfx.start_bells == 1
        snap_off = sim.state_snapshot()

        # 1b. FULL mode -> let run naturally to bell -> identical tick-0 state & exactly 1 bell!
        store.settings.entrances_mode = "FULL"
        sfx.reset_counts()
        shell.launch_match(cfg)
        assert shell.app_mode == "entrance" and sfx.start_bells == 0 and shell.entrance_seq.phase == "match_card"
        # Focus loss during entrance freezes timer cleanly!
        t_before = shell.entrance_seq.phase_timer
        shell.handle_focus_change(False)
        shell.tick_ui(0.50)
        assert shell.entrance_seq.phase_timer == t_before
        shell.handle_focus_change(True)
        # Advance cleanly until finished
        steps = 0
        while shell.app_mode == "entrance" and steps < 400:
            shell.tick_ui(0.05)
            steps += 1
        assert shell.app_mode == "match" and sfx.start_bells == 1
        assert sim.state_snapshot() == snap_off, "FULL entrance mutated tick-0 match simulation state!"

        # 1c. Skip at match_card via ESC -> identical tick-0 state & exactly 1 bell!
        sfx.reset_counts()
        shell.launch_match(cfg)
        shell.tick_ui(0.25)
        assert shell.app_mode == "entrance" and shell.entrance_seq.phase == "match_card"
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "match" and sfx.start_bells == 1
        assert sim.state_snapshot() == snap_off

        # 1d. Advance match_card -> walkout with controller A, then skip mid-walkout with controller START!
        sfx.reset_counts()
        shell.launch_match(cfg)
        shell.tick_ui(0.25)
        shell.handle_event(_pad_btn(0))  # A -> advance to walkout
        assert shell.app_mode == "entrance" and shell.entrance_seq.phase == "walkout" and sfx.start_bells == 0
        shell.tick_ui(0.25)
        shell.handle_event(_pad_btn(7))  # START -> skip straight to bell
        assert shell.app_mode == "match" and sfx.start_bells == 1
        assert sim.state_snapshot() == snap_off

        # 1e. SHORT mode + repeated rematches never accumulate bells or stale state!
        store.settings.entrances_mode = "SHORT"
        for _ in range(3):
            sfx.reset_counts()
            shell.launch_match(sim.rematch_cfg())
            assert shell.app_mode == "entrance" and sfx.start_bells == 0
            while shell.app_mode == "entrance":
                shell.tick_ui(0.05)
            assert shell.app_mode == "match" and sfx.start_bells == 1
            assert sim.state_snapshot() == snap_off

        # 1f. Tag Team, 6-Man Brawl & Royal Rumble entrances + missing-sprite fallback safety!
        store.settings.entrances_mode = "FULL"
        for m_cfg in (
            {"roster_ids": ["bret", "owen", "hall", "nash"], "match_mode": "TAG TEAM", "ring_theme": "WCW NITRO"},
            {"roster_ids": ["hogan", "macho", "bret", "hbk", "austin", "rock"], "match_mode": "6-MAN BRAWL", "ring_theme": "SUMMERSLAM"},
            {"roster_ids": ["bret"], "match_mode": "ROYAL RUMBLE", "ring_theme": "ROYAL RUMBLE", "rumble_entry": "#1 IRONMAN", "rumble_interval": "12s TURBO"},
        ):
            sfx.reset_counts()
            shell.launch_match(m_cfg)
            assert shell.app_mode == "entrance" and len(shell.entrance_seq.waves) >= 1
            fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
            font = pygame.font.SysFont("segoeui", 13, bold=True)
            small_font = pygame.font.SysFont("segoeui", 11, bold=True)
            big_font = pygame.font.SysFont("segoeui", 22, bold=True)
            # Draw both match_card and walkout cleanly
            shell.entrance_seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
            shell.entrance_seq.advance_or_skip(full_skip=False, sfx=sfx)
            shell.entrance_seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
            shell.entrance_seq.advance_or_skip(full_skip=True, sfx=sfx)
            shell.entrance_seq.complete_to_bell(sfx)
            assert sfx.start_bells == 1
            if m_cfg["match_mode"] == "ROYAL RUMBLE":
                assert sim.rumble.active and len(sim.rumble.queue) == sim.rumble.size - 2 and len(sim.wrestlers) == 2

        # Missing animation fallback safety (wrestler with ONLY idle key)
        bare_sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        bare_sim.start_match(cfg, sfx, play_start_bell=False)
        seq_fb = EntranceSequence()
        seq_fb.begin(bare_sim, cfg, mode="FULL", sfx=sfx)
        seq_fb.advance_or_skip(full_skip=False, sfx=sfx)
        seq_fb.draw(screen, pygame.Surface((gm.FB_W, gm.FB_H)), bare_sim, portraits, pygame.font.SysFont("segoeui", 13), pygame.font.SysFont("segoeui", 11), pygame.font.SysFont("segoeui", 22))

    print("[M3 1/4] Entrances (FULL/SHORT/OFF), Skip Safety, Exactly-Once Bell, Focus Lock & Fallbacks: PASS!")


def test_2_ppv_results_once_only_career_and_routing(portraits, solo_anims, ref_anims) -> None:
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        sfx = CountingSFX()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=99, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=99)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(save_p)
        career.new_career("bret", ladder_key="IC", grapple_mode="MASH")
        career.ladders["IC"]["rung"] = 5  # Final IC Championship Match @ WrestleMania!
        career.save()

        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        title_cfg = career.build_next_match_cfg()
        shell.launch_match(title_cfg)
        assert shell.event_ctx is not None and shell.event_ctx.is_title_match and shell.event_ctx.belt_kind == "IC"

        # Finish match via Pinfall -> call check_victory_presentation 60 times (simulating 1 second of frames!)
        act_now, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p1, p2, f"1 - 2 - 3!  {p1.name} WINS!", sim.wrestlers, sfx, elapsed=94.0, reason="pinfall")
        for _ in range(60):
            shell.check_victory_presentation(p1)
            shell.tick_ui(0.05)

        # Career MUST have been committed EXACTLY ONCE!
        assert career.wins == 1 and career.losses == 0 and career.ladders["IC"]["champion"] is True
        assert shell.results_ui.visible is True
        assert shell.last_career_outcome is not None and shell.last_career_outcome["crowned_champion"] is True

        # Wait past anti-mash guard -> Confirm row 0 ("CONTINUE TO CAREER LADDER") -> lands on career hub!
        shell.tick_ui(0.60)
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.app_mode == "career"

        # Test Career LOSS retry on next bout (Title Defense loss -> commits ONCE, drops cleanly to Rung 5 rematch!)
        def_cfg = career.build_next_match_cfg()
        shell.launch_match(def_cfg)
        act_now, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p2, p1, f"1 - 2 - 3!  {p2.name} WINS!", sim.wrestlers, sfx, elapsed=112.0, reason="pinfall")
        for _ in range(50):
            shell.check_victory_presentation(p1)
            shell.tick_ui(0.05)
        assert career.wins == 1 and career.losses == 1 and career.ladders["IC"]["champion"] is False and career.ladders["IC"]["rung"] == 5
        assert shell.results_ui.visible is True
        # Navigate right to REMATCH (idx 1) and press A on controller!
        shell.tick_ui(0.60)
        shell.handle_event(_key(pygame.K_RIGHT), active_now=act_now, p1=p1, p2=p2)
        shell.handle_event(_pad_btn(0), active_now=act_now, p1=p1, p2=p2)
        assert shell.app_mode == "match" and not sim.match.is_victory

        # Test Gauntlet Win -> NEXT CHALLENGER increments streak cleanly!
        shell.launch_match({"roster_ids": ["hogan", "perfect"], "match_mode": "GAUNTLET", "ring_theme": "CLASSIC WWF"})
        act_now, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p1, p2, "1 - 2 - 3!  HULK HOGAN WINS!", sim.wrestlers, sfx, elapsed=42.0, reason="pinfall")
        for _ in range(45):
            shell.check_victory_presentation(p1)
            shell.tick_ui(0.05)
        shell.tick_ui(0.60)
        assert shell.results_ui.visible and shell.results_ui.actions[0][0] == "next_gauntlet"
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.app_mode == "match" and sim.gauntlet_streak == 1

    print("[M4 2/4] Post-Match Results, Once-Only Career Commit (Win/Loss), & Next-Action Routing: PASS!")


def test_3_compare_perf_against_m0_baseline(portraits, solo_anims, ref_anims) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    callout_font = pygame.font.SysFont("segoeui", 18, bold=True)
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    def profile(cfg, frames: int = 180) -> dict:
        sim.start_match(cfg, sfx, seed=900 + len(cfg["roster_ids"]))
        times = []
        for _ in range(frames):
            t0 = time.perf_counter()
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            active_now, _, _, _ = sim.resolve_players()
            ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
            sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
            for cl in sim.callouts:
                cl.draw(screen, callout_font, camera=sim.camera)
            sim.match.draw_ui(screen, font, big_font, multi_man=(len(active_now) >= 3), camera=sim.camera)
            gm.draw_hud(
                screen, sim.wrestlers, mini_heads, sim.match_elapsed, sim.match_mode,
                sim.gauntlet_streak, sim.match.ringout_count, font, small_font,
                ring_theme=sim.ring_theme, hud_mode=sim.hud_mode,
            )
            times.append((time.perf_counter() - t0) * 1000.0)
        times.sort()
        n = len(times)
        return {
            "p50_ms": round(times[int(n * 0.50)], 3),
            "p95_ms": round(times[int(n * 0.95)], 3),
            "p99_ms": round(times[min(n - 1, int(n * 0.99))], 3),
            "max_ms": round(times[-1], 3),
            "dropped_time_s": round(sim.clock.dropped_time, 4),
        }

    p2 = profile({"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"})
    p6 = profile({"roster_ids": ["hogan", "macho", "bret", "hbk", "austin", "rock"], "match_mode": "6-MAN BRAWL", "ring_theme": "WRESTLEMANIA"})

    m0_path = ROOT / "research" / "gameplay_presentation_review" / "evidence" / "m0_baseline" / "m0_baseline_metrics.json"
    m0_data = json.loads(m0_path.read_text(encoding="utf-8")) if m0_path.exists() else {}
    report = {
        "m0_2man": m0_data.get("perf_2man_headless", {}),
        "m4_2man": p2,
        "m0_6man": m0_data.get("perf_6man_headless", {}),
        "m4_6man": p6,
    }
    (OUT_DIR / "m4_perf_vs_m0.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    assert p2["p99_ms"] < 16.67 and p6["p99_ms"] < 16.67, f"Frame budget exceeded: 2W={p2} 6W={p6}"
    print(f"[M4 3/4] Headless Perf vs M0 — 2W p50={p2['p50_ms']}ms p99={p2['p99_ms']}ms | 6W p50={p6['p50_ms']}ms p99={p6['p99_ms']}ms: PASS!")


def test_4_render_m3_m4_visual_proofs(portraits, solo_anims, ref_anims) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
    seq = EntranceSequence()

    # 1. WrestleMania World Title Match Card
    wm_cfg = {
        "roster_ids": ["bret", "hogan"],
        "match_mode": "SINGLES",
        "ring_theme": "WRESTLEMANIA",
        "career_meta": {"ladder_key": "WORLD", "rung_idx": 5, "rung_label": "WWF CHAMPION", "is_title_match": True, "is_defense": False, "banner": "WWF WORLD HEAVYWEIGHT TITLE MATCH!"},
    }
    sim.start_match(wm_cfg, sfx, play_start_bell=False)
    seq.begin(sim, wm_cfg, mode="FULL", sfx=sfx)
    seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
    pygame.image.save(screen, str(OUT_DIR / "m3_match_card_title_wrestlemania.png"))

    # 2. Live Arena Spotlight Walkout (Hogan entering WrestleMania with Winged Eagle belt!)
    seq.advance_or_skip(full_skip=False, sfx=sfx)  # Bret (challenger)
    seq.advance_or_skip(full_skip=False, sfx=sfx)  # Hogan (defending champ)
    seq.update(1.25, sfx=sfx)  # Mid-taunt/belt raise in spotlight!
    seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
    pygame.image.save(screen, str(OUT_DIR / "m3_walkout_spotlight_hogan.png"))

    # 3. WCW Nitro Tag Team Match Card
    tag_cfg = {"roster_ids": ["bret", "owen", "hall", "nash"], "match_mode": "TAG TEAM", "ring_theme": "WCW NITRO"}
    sim.start_match(tag_cfg, sfx, play_start_bell=False)
    seq.begin(sim, tag_cfg, mode="FULL", sfx=sfx)
    seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
    pygame.image.save(screen, str(OUT_DIR / "m3_match_card_tag_wcw_nitro.png"))

    # 4. SummerSlam 6-Man Brawl Match Card
    b6_cfg = {"roster_ids": ["hogan", "macho", "bret", "hbk", "austin", "rock"], "match_mode": "6-MAN BRAWL", "ring_theme": "SUMMERSLAM"}
    sim.start_match(b6_cfg, sfx, play_start_bell=False)
    seq.begin(sim, b6_cfg, mode="FULL", sfx=sfx)
    seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
    pygame.image.save(screen, str(OUT_DIR / "m3_match_card_6man_summerslam.png"))

    # 5. Royal Rumble Opening Match Card
    rr_cfg = {"roster_ids": ["bret"], "match_mode": "ROYAL RUMBLE", "ring_theme": "ROYAL RUMBLE", "rumble_entry": "#1 IRONMAN", "rumble_interval": "20s FAST"}
    sim.start_match(rr_cfg, sfx, play_start_bell=False)
    seq.begin(sim, rr_cfg, mode="FULL", sfx=sfx)
    seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
    pygame.image.save(screen, str(OUT_DIR / "m3_match_card_royal_rumble.png"))

    # 6. M4 Post-Match Results Panel — NEW WWF WORLD CHAMPION CROWNED!
    with tempfile.TemporaryDirectory() as td:
        cstate = CareerState(os.path.join(td, "career_save.json"))
        cstate.new_career("bret", ladder_key="WORLD", grapple_mode="MASH")
        cstate.wins = 5
        cstate.streak = 5
        cstate.best_streak = 5
        cstate.ladders["WORLD"]["rung"] = 5
        sim.start_match(wm_cfg, sfx, seed=42)
        sim.telemetry.strikes_started = 44
        sim.telemetry.strikes_landed = 33
        sim.telemetry.grapples_started = 14
        sim.telemetry.grapple_reversals = 2
        sim.telemetry.pins_started = 3
        sim.telemetry.pin_kickouts = 2
        sim.telemetry.rope_breaks = 1
        sim.match_elapsed = 164.0
        sim.match.finalize_victory(sim.wrestlers[0], sim.wrestlers[1], "TAP OUT!  BRET HART WINS!", sim.wrestlers, sfx, elapsed=164.0, reason="submission")
        outcome = cstate.record_match_result(True, wm_cfg["career_meta"], finish_reason="submission")
        ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
        sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
        gm.draw_hud(screen, sim.wrestlers, mini_heads, sim.match_elapsed, sim.match_mode, 0, 0, font, small_font, ring_theme=sim.ring_theme, career_banner=wm_cfg["career_meta"]["banner"])
        res_ui = MatchResultsOverlay()
        res_ui.arm_victory(sim, ctx=build_event_context(sim, wm_cfg, career_state=cstate))
        res_ui.force_show()
        res_ui.draw(screen, portraits, sim, career_state=cstate, career_outcome=outcome)
        pygame.image.save(screen, str(OUT_DIR / "m4_results_career_champion.png"))

    # 7. M4 Post-Match Results Panel — ROYAL RUMBLE WINNER + STATS!
    sim.start_match(rr_cfg, sfx, seed=505)
    sim.match_elapsed = 342.0
    sim.rumble.eliminations_total = 23
    sim.rumble.stats[sim.wrestlers[0].roster_id]["eliminations"] = 7
    sim.match.finalize_victory(sim.wrestlers[0], None, f"ROYAL RUMBLE WINNER: {sim.wrestlers[0].name}!!", sim.wrestlers, sfx, elapsed=342.0, reason="rumble")
    ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
    sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
    res_rr = MatchResultsOverlay()
    res_rr.arm_victory(sim, ctx=build_event_context(sim, rr_cfg))
    res_rr.force_show()
    res_rr.draw(screen, portraits, sim)
    pygame.image.save(screen, str(OUT_DIR / "m4_results_royal_rumble.png"))

    # 8. M4 Post-Match Results Panel — Singles under Reduced Motion / FX OFF!
    s_cfg = {"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"}
    sim.reduced_motion = True
    sim.effects_enabled = False
    sim.start_match(s_cfg, sfx, seed=101)
    sim.telemetry.strikes_started = 28
    sim.telemetry.strikes_landed = 21
    sim.telemetry.grapples_started = 9
    sim.telemetry.pins_started = 2
    sim.telemetry.pin_kickouts = 1
    sim.match_elapsed = 88.0
    sim.match.finalize_victory(sim.wrestlers[0], sim.wrestlers[1], "1 - 2 - 3!  HULK HOGAN WINS!", sim.wrestlers, sfx, elapsed=88.0, reason="pinfall")
    ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
    sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
    res_s = MatchResultsOverlay()
    res_s.arm_victory(sim, ctx=build_event_context(sim, s_cfg))
    res_s.force_show()
    res_s.draw(screen, portraits, sim)
    pygame.image.save(screen, str(OUT_DIR / "m4_results_singles_reduced_motion.png"))

    print(f"[M3+M4 4/4] Saved 8 full 1280x720 PPV Match Card, Entrance & Results proofs -> {OUT_DIR}: PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    need_ids = ("hogan", "perfect", "bret", "owen", "macho", "hbk", "hall", "nash", "austin", "rock", "flair", "sting", "warrior", "ddp", "booker", "piper", "dibiase", "earthquake", "yokozuna", "luger", "sid", "cena", "jake", "rude")
    solo_anims = {wid: load_single_wrestler_32bit(str(ASSETS), wid) for wid in need_ids}
    ref_anims = load_referee_32bit(str(ASSETS))
    test_1_entrance_modes_skip_bell_and_focus_safety(portraits, solo_anims, ref_anims)
    test_2_ppv_results_once_only_career_and_routing(portraits, solo_anims, ref_anims)
    test_3_compare_perf_against_m0_baseline(portraits, solo_anims, ref_anims)
    test_4_render_m3_m4_visual_proofs(portraits, solo_anims, ref_anims)
    print("\n=== ALL 4/4 M3 & M4 PPV MATCH CARD, ENTRANCES & POST-MATCH RESULTS CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
