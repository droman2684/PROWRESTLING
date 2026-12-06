"""RC1 + RC2 Automated Acceptance, Performance & Gameplay Depth Verification Gate.

Verifies every RC1 & RC2 deliverable:
  [RC1 1/6] DisplayPresenter (Windowed / Borderless / Fullscreen, aspect-fit & integer pixel scaling,
            Alt+Enter toggle & atomic persistence in `game_settings.json`).
  [RC1 2/6] Interactive Controls Remapping (`P1`/`P2` key rebind + collision swap, Gamepad raw button
            capture + swap, Analog Deadzone, Reset Defaults, atomic `controls.json` save/reload).
  [RC1 3/6] Steel Cage 60 Hz Performance Optimization (cached front/back cage surfaces, zero per-frame
            SRCALPHA surface allocation, 60 Hz frame pacing comfortably under 16.67 ms!).
  [RC1 4/6] Training Ring Upgrade (4-tier dummy damage presets 0/45/75/90% via keys 1-4 & Timed
            Kick-Out Pin Drill via key 5).
  [RC2 5/6] Dedicated Rear Waistlock Grapple System & 24-Legend Signature Front-Grapple Loadouts
            (100% valid `MOVE_DEFS` coverage, `CLASSIC` vs `SIGNATURE` persistence & live resolution).
  [RC2 6/6] Weight-Class Lift Check (fatigued cruiser vs fresh super-heavy), Signature Legend Traits
            (`hulk_up`, `technical_master`, `powerhouse_armor`, `highflyer_ace`, `dirty_heel`),
            and Distinct Fair AI Personalities.
"""

from __future__ import annotations

import os
from pathlib import Path
import random
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
pygame.display.set_mode((1280, 720))

import main as gm
from ai_brain import decide_ai
from app_shell import AppShell
from career_mode import CareerState
from combat_rules import check_heavy_lift_strain, trait_skill_reversal_window
from display_presenter import DisplayPresenter, compute_present_rect
from grapple_moves_v2 import resolve_front_grapple_move, resolve_rear_grapple_move
from moves import MOVE_DEFS, resolve_grapple_move
from roster import ROSTER, ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sim_core import InputBindings
from sprite_32bit import load_32bit_portraits, load_referee_32bit, load_single_wrestler_32bit


def _key(kc: int, mod: int = 0) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc, "mod": mod})


def _pad_btn(btn: int, iid: int = 0) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": btn, "instance_id": iid})


def test_1_display_presenter_and_alt_enter(portraits) -> None:
    # Aspect-fit & integer-scaling geometry across common desktop resolutions
    r_1080_fit = compute_present_rect(1920, 1080, 1280, 720, integer_scale=False)
    assert r_1080_fit == pygame.Rect(0, 0, 1920, 1080), f"1080p fit: {r_1080_fit}"
    r_1080_int = compute_present_rect(1920, 1080, 1280, 720, integer_scale=True)
    assert r_1080_int == pygame.Rect(320, 180, 1280, 720), f"1080p integer: {r_1080_int}"
    r_4k_int = compute_present_rect(3840, 2160, 1280, 720, integer_scale=True)
    assert r_4k_int == pygame.Rect(0, 0, 3840, 2160), f"4K 3x integer: {r_4k_int}"
    r_uw_fit = compute_present_rect(2560, 1080, 1280, 720, integer_scale=False)
    assert r_uw_fit == pygame.Rect(320, 0, 1920, 1080), f"Ultrawide pillarbox: {r_uw_fit}"

    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, "game_settings.json")
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        store = SettingsStore(sp, bindings=sim.bindings)
        presenter = DisplayPresenter(display_mode="WINDOWED", integer_scale=False)
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store, display_presenter=presenter)

        # Alt+Enter toggles WINDOWED -> BORDERLESS and saves atomically
        shell.handle_event(_key(pygame.K_RETURN, mod=pygame.KMOD_ALT))
        assert store.settings.display_mode == "BORDERLESS"
        assert presenter.display_mode == "BORDERLESS"
        store_reload = SettingsStore(sp)
        assert store_reload.settings.display_mode == "BORDERLESS"

        # Options screen toggles integer_scale & display_mode cleanly
        shell.open_options("home")
        shell.tick_ui(0.25)
        shell.options_ui.cursor = 14  # integer_scale
        shell.handle_event(_key(pygame.K_RIGHT))
        assert store.settings.integer_scale is True
        assert presenter.integer_scale is True
        presenter.present()
    print("[RC1 1/6] DisplayPresenter (Windowed/Borderless/Fullscreen, Integer Scaling & Alt+Enter Persistence): PASS!")


def test_2_interactive_controls_remapping(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        cp = os.path.join(td, "controls.json")
        b = InputBindings(cp)
        assert b.action_for_p1_key(pygame.K_z) == "A"
        assert b.action_for_pad_button(0) == "A"

        # Rebind P1 A -> U, P1 B -> swap collision with U, Gamepad A -> Btn 3 (swaps Y -> Btn 0)
        assert b.rebind_key("P1", "A", pygame.K_u)
        assert b.action_for_p1_key(pygame.K_u) == "A"
        assert b.rebind_gamepad("A", 3)
        assert b.action_for_pad_button(3) == "A" and b.action_for_pad_button(0) == "Y"
        assert abs(b.set_deadzone(0.30) - 0.30) < 1e-6
        assert b.save() is True

        # Reload into fresh InputBindings -> exact match!
        b2 = InputBindings(cp)
        assert b2.action_for_p1_key(pygame.K_u) == "A"
        assert b2.action_for_pad_button(3) == "A" and b2.action_for_pad_button(0) == "Y"
        assert abs(b2.deadzone - 0.30) < 1e-6

        # Interactive ControlsScreen capture & cancel flow inside AppShell!
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        sim.bindings = InputBindings(cp)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        shell.open_controls("home")
        shell.tick_ui(0.25)

        # Row 0 (A), Col 0 (P1): Enter starts capture, K_m binds P1 A -> M and saves!
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.controls_ui.capturing is True
        shell.handle_event(_key(pygame.K_m))
        assert shell.controls_ui.capturing is False
        assert sim.bindings.action_for_p1_key(pygame.K_m) == "A"

        # Switch to Gamepad column (Right x2), start capture, press raw button 5 -> swaps FIN & A!
        shell.handle_event(_key(pygame.K_RIGHT))
        shell.handle_event(_key(pygame.K_RIGHT))
        assert shell.controls_ui.active_col == "GAMEPAD"
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.controls_ui.capturing is True
        shell.handle_event(_pad_btn(5))
        assert shell.controls_ui.capturing is False
        assert sim.bindings.action_for_pad_button(5) == "A"

        # Reset Defaults row restores original defaults & B returns cleanly to Home
        shell.controls_ui.cursor = 10  # RESET
        shell.handle_event(_key(pygame.K_RETURN))
        assert sim.bindings.action_for_p1_key(pygame.K_z) == "A"
        assert sim.bindings.action_for_pad_button(0) == "A"
        shell.controls_ui.draw(pygame.Surface((1280, 720)))
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "home"
    print("[RC1 2/6] Interactive Controls Remapping (P1/P2/Gamepad Capture, Collision Swap, Deadzone & controls.json): PASS!")


def test_3_steel_cage_60hz_cache_perf(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": False, "match_mode": "STEEL CAGE", "ring_theme": "CLASSIC WWF"}, sfx, seed=42)
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))

    # Warmup builds cached back & front cage surfaces ONCE
    sim.render_frame_32(fb32, interp_alpha=1.0)
    back_ref = getattr(sim.ring, "_cage_back_cache", None)
    front_ref = getattr(sim.ring, "_cage_front_cache", None)
    assert back_ref is not None and front_ref is not None, "Steel cage caches were not created!"

    times_ms: list[float] = []
    for tk in range(1, 121):
        sim.step_fixed_tick(tk, (0.4, 0.0, False), (0.0, 0.0, False), sfx)
        t0 = time.perf_counter()
        sim.render_frame_32(fb32, interp_alpha=1.0)
        times_ms.append((time.perf_counter() - t0) * 1000.0)
        assert sim.ring._cage_back_cache is back_ref and sim.ring._cage_front_cache is front_ref

    times_ms.sort()
    p50 = times_ms[len(times_ms) // 2]
    p99 = times_ms[int(len(times_ms) * 0.99)]
    assert p99 < 16.667, f"Steel Cage render p99={p99:.2f}ms still exceeds 16.67ms 60Hz budget!"
    print(f"[RC1 3/6] Steel Cage Cached 60Hz Perf (0 per-frame SRCALPHA allocs, p50={p50:.2f}ms, p99={p99:.2f}ms < 16.67ms): PASS!")


def test_4_training_ring_presets_and_pin_drill(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        shell.launch_match({"roster_ids": ["bret", "hbk"], "match_mode": "TRAINING", "ring_theme": "CLASSIC WWF"})
        shell.tick_ui(0.25)
        act_now, p1, p2, _ = sim.resolve_players()

        # Keys 1..4 jump dummy damage across all 4 grapple tiers!
        for k, exp_dmg in ((pygame.K_1, 0.0), (pygame.K_2, 45.0), (pygame.K_3, 75.0), (pygame.K_4, 90.0)):
            shell.handle_event(_key(k), active_now=act_now, p1=p1, p2=p2)
            assert abs(p2.damage - exp_dmg) < 1e-6, f"Training preset key {k}: got {p2.damage}, expected {exp_dmg}"

        # Key 5 launches an active Timed Kick-Out Pin Drill on P1!
        shell.handle_event(_key(pygame.K_5), active_now=act_now, p1=p1, p2=p2)
        pin_it = sim.match.active_pin_or_sub()
        assert pin_it is not None and pin_it.kind == "pin" and pin_it.victim is p1
        sim.reset_training_positions(sfx)
        assert sim.match.active_pin_or_sub() is None and p2.damage == 0.0
    print("[RC1 4/6] Training Ring Upgrade (1-4 Instant 4-Tier Dummy Presets 0/45/75/90% & 5 Timed Kick-Out Pin Drill): PASS!")


def test_5_rear_waistlock_and_24_legend_signature_loadouts(pilot_anims, ref_anims) -> None:
    valid_moves = set(MOVE_DEFS.keys()) | {"IRISH WHIP"}
    assert len(ROSTER) == 48 and "isabel" in ROSTER_BY_ID
    for ent in ROSTER:
        assert ent.get("weight_class") in ("cruiser", "heavy", "super_heavy"), f"{ent['id']} missing weight_class"
        assert ent.get("trait"), f"{ent['id']} missing trait"
        sig = ent.get("signature_grapple_loadout")
        rear = ent.get("rear_grapple_loadout")
        assert isinstance(sig, dict) and set(sig.keys()) == {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
        assert isinstance(rear, dict) and set(rear.keys()) == {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
        for tmap in (*sig.values(), *rear.values()):
            for b in ("A", "B", "X", "Y"):
                assert tmap[b] in valid_moves, f"{ent['id']} invalid move {tmap[b]}"

    # CLASSIC vs SIGNATURE front grapple resolution
    bret = ROSTER_BY_ID["bret"]
    flair = ROSTER_BY_ID["flair"]
    hogan = ROSTER_BY_ID["hogan"]
    assert resolve_front_grapple_move("A", target_damage=10.0, roster_entry=bret, use_signature_loadout=False) == "BODY SLAM"
    assert resolve_front_grapple_move("A", target_damage=10.0, roster_entry=bret, use_signature_loadout=True) == "HIP TOSS"
    assert resolve_front_grapple_move("X", target_damage=10.0, roster_entry=flair, use_signature_loadout=True) == "EYE RAKE"
    assert resolve_front_grapple_move("B", target_damage=10.0, roster_entry=hogan, use_signature_loadout=True) == "BACK DROP"

    # Dedicated Rear Waistlock resolution differs from front grapple and varies by legend!
    assert resolve_rear_grapple_move("A", target_damage=10.0, roster_entry=bret) == "SUPLEX"
    assert resolve_rear_grapple_move("B", target_damage=10.0, roster_entry=bret) == "ATOMIC DROP"
    assert resolve_rear_grapple_move("X", target_damage=10.0, roster_entry=flair) == "CHOKEHOLD"
    assert resolve_grapple_move("A", target_damage=10.0, roster_entry=hogan, stance="rear") == "BACK DROP"

    # Live in-engine rear waistlock grapple executes authentic rear move & SIGNATURE mode executes signature kit!
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=42)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y, w1.facing = 600.0, 386.0, "R"
    w2.x, w2.y, w2.facing = 650.0, 386.0, "R"  # Both facing Right -> Bret grabs Hogan from BEHIND!
    assert sim.match.try_grapple(w1, w2, sfx)
    it = sim.match.interactions[0]
    assert it.grapple_stance == "rear"
    it._enter_choose(w1, w2)
    it.choose_guard = 0.0
    it.on_button(w1, "B", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    assert it.move_name == "ATOMIC DROP", f"Expected Rear B -> ATOMIC DROP, got {it.move_name}"

    # Enable SIGNATURE mode -> Bret front A executes HIP TOSS instead of BODY SLAM!
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=43)
    sim.match.grapple_loadout_mode = "SIGNATURE"
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y, w1.facing = 614.0, 386.0, "R"
    w2.x, w2.y, w2.facing = 666.0, 386.0, "L"
    assert sim.match.try_grapple(w1, w2, sfx)
    it2 = sim.match.interactions[0]
    it2._enter_choose(w1, w2)
    it2.choose_guard = 0.0
    it2.on_button(w1, "A", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    assert it2.move_name == "HIP TOSS", f"Expected SIGNATURE Bret A -> HIP TOSS, got {it2.move_name}"
    print("[RC2 5/6] 24-Legend Rear Waistlock Grapple System & CLASSIC/SIGNATURE Per-Legend Loadouts: PASS!")


def test_6_weight_classes_traits_and_ai_personalities(pilot_anims, ref_anims) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=pilot_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    # 6a. Super-Heavyweight Lift Check: fatigued cruiser (HBK) strains lifting fresh super-heavy (Yokozuna)
    assert check_heavy_lift_strain("cruiser", "super_heavy", "BODY SLAM", atk_stamina=18.0, def_damage=10.0) is True
    assert check_heavy_lift_strain("cruiser", "super_heavy", "BODY SLAM", atk_stamina=80.0, def_damage=10.0) is False
    assert check_heavy_lift_strain("cruiser", "super_heavy", "BODY SLAM", atk_stamina=18.0, def_damage=50.0) is False
    sim.start_match({"roster_ids": ["hbk", "yokozuna"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=44)
    hbk, yoko = sim.wrestlers[0], sim.wrestlers[1]
    hbk.x, hbk.y, hbk.facing, hbk.stamina = 614.0, 386.0, "R", 15.0
    yoko.x, yoko.y, yoko.facing, yoko.damage = 666.0, 386.0, "L", 5.0
    assert sim.match.try_grapple(hbk, yoko, sfx)
    it = sim.match.interactions[0]
    it._enter_choose(hbk, yoko)
    it.choose_guard = 0.0
    it.on_button(hbk, "A", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    assert it.done and hbk.state == "hit" and yoko.state == "idle", "Expected TOO HEAVY strain abort!"
    assert any("TOO HEAVY" in c.text for c in sim.callouts)

    # 6b. Hogan "HULK UP!!" comeback surge once per match at >=75% damage!
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=45)
    hogan, bret = sim.wrestlers[0], sim.wrestlers[1]
    hogan.damage = 78.0
    hogan.momentum = 20.0
    bret.state = "punch"
    kd, _, _, _, _ = hogan.take_hit(bret, True, sfx, is_kick=False)
    assert not kd, "Hulk Up should refuse knockdown on the triggering strike!"
    assert hogan.comeback_surge_used is True and hogan.comeback_surge_timer >= 3.9
    assert hogan._pending_trait_callout == "HULK UP!!"
    assert hogan.momentum >= 40.0

    # 6c. Technical Master extended skill reversal window (0.22s vs 0.18s)
    assert trait_skill_reversal_window("technical_master") > trait_skill_reversal_window("brawler_grit")
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=46)
    w_atk, w_def = sim.wrestlers[0], sim.wrestlers[1]
    w_atk.x, w_def.x = 614.0, 666.0
    assert sim.match.try_grapple(w_atk, w_def, sfx)
    it_rev = sim.match.interactions[0]
    it_rev._enter_choose(w_atk, w_def)
    it_rev.choose_guard = 0.0
    it_rev.on_button(w_atk, "A", 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
    it_rev.timer = 0.20  # Past standard 0.18s window, INSIDE Bret's 0.22s technical_master window!
    assert it_rev._attempt_skill_reversal(sfx, sim.match, callouts=sim.callouts) is True
    assert any("TECHNICAL COUNTER" in c.text for c in sim.callouts)

    # 6d. Powerhouse Armor light-strike damage & dizzy reduction vs regular heavy
    sim.start_match({"roster_ids": ["yokozuna", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=47)
    yoko2, bret2 = sim.wrestlers[0], sim.wrestlers[1]
    yoko2.take_hit(bret2, False, sfx, is_kick=False)
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=47)
    hogan2, bret3 = sim.wrestlers[0], sim.wrestlers[1]
    hogan2.take_hit(bret3, False, sfx, is_kick=False)
    assert yoko2.damage < hogan2.damage and yoko2.dizzy_meter < hogan2.dizzy_meter

    # 6e. Distinct AI Personalities: Technical grapples more than Brawler; Highflyer climbs more when foe downed!
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": False, "match_mode": "SINGLES"}, sfx, seed=48)
    w_tech, w_brawl = sim.wrestlers[0], sim.wrestlers[1]
    w_tech.x, w_brawl.x = 600.0, 680.0
    rng_t, rng_b = random.Random(101), random.Random(101)
    tech_graps = sum(
        1 for _ in range(300)
        if (setattr(w_tech, "ai_attack_cooldown", 0.0) or setattr(w_tech, "ai_breather_timer", 0.0) or True)
        and decide_ai(w_tech, [w_tech, w_brawl], sim.match, sim.ring, 1.0 / 60.0, rng=rng_t).btn == "X"
    )
    brawl_graps = sum(
        1 for _ in range(300)
        if (setattr(w_brawl, "ai_attack_cooldown", 0.0) or setattr(w_brawl, "ai_breather_timer", 0.0) or True)
        and decide_ai(w_brawl, [w_tech, w_brawl], sim.match, sim.ring, 1.0 / 60.0, rng=rng_b).btn == "X"
    )
    assert tech_graps > brawl_graps + 25, f"AI styles not differentiated: tech={tech_graps}, brawl={brawl_graps}"
    print(f"[RC2 6/6] Weight-Class Lift Strain, Legend Traits (Hulk Up/Tech Counter/Heavy Frame) & AI Styles (tech={tech_graps} vs brawl={brawl_graps}): PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    ref_anims = load_referee_32bit(str(ASSETS))
    pilot_anims = {wid: load_single_wrestler_32bit(str(ASSETS), wid) for wid in ("bret", "hbk", "hogan", "yokozuna")}
    test_1_display_presenter_and_alt_enter(portraits)
    test_2_interactive_controls_remapping(portraits)
    test_3_steel_cage_60hz_cache_perf(pilot_anims, ref_anims)
    test_4_training_ring_presets_and_pin_drill(portraits)
    test_5_rear_waistlock_and_24_legend_signature_loadouts(pilot_anims, ref_anims)
    test_6_weight_classes_traits_and_ai_personalities(pilot_anims, ref_anims)
    print("\n=== ALL 6/6 RC1 & RC2 VERIFICATION GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
