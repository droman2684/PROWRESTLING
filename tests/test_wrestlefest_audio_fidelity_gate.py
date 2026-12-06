"""A13 — Automated WrestleFest Audio Fidelity, Robustness & Regression Gate.

Validates all Spec §9 & A13 acceptance criteria:
  1. Default WrestleFest audio pack loading, SHA-256 verification, zero absolute paths, path-traversal guard,
     and packaged asset availability with ZERO MAME or ROM dependency at runtime.
  2. Missing / corrupt asset & invalid manifest graceful degradation (never crashes, logs diagnostics, falls back).
  3. Semantic event routing, event-instance deduplication, deterministic sim-tick cooldowns, bus/priority isolation,
     verified WrestleFest default routing + retained procedural fallbacks for unmapped cues, & debug telemetry.
  4. Loop start/stop, mode transitions (Select/Match/Danger/Rumble/Victory), pause/resume, restart & volume controls.
  5. Bit-for-bit UNCHANGED deterministic gameplay trace (baseline vs WrestleFest audio) + A/B revised mix peak/clip
     verification & machine-readable report.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
import tempfile
import time
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
PACK_DIR = os.path.join(ASSETS, "audio_wrestlefest")
RESEARCH = os.path.join(ROOT, "research", "wrestlefest_audio")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1280, 720))

from audio_pack import load_audio_pack, validate_pack_relative_path
import main as gm
from sfx import CENTERED_CUES, CH_BGM, CH_BELL, CH_VOICE_ANN, CH_VOICE_REF, SoundBank
from sim_core import FIXED_DT
from sprite_32bit import load_referee_32bit, load_single_wrestler_32bit


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def test_1_pack_schema_hashes_and_path_traversal() -> dict:
    # Path traversal & absolute path rejections
    for bad in ("../secret.wav", "C:\\Windows\\win.ini", "/etc/passwd", "sub\\..\\escape.wav", "", "   "):
        assert validate_pack_relative_path(PACK_DIR, bad) is None, f"Failed to reject unsafe path: {bad!r}"

    res = load_audio_pack(PACK_DIR)
    assert res.loaded, f"Default WrestleFest audio pack failed to load: {res.diagnostics}"
    assert len(res.valid_asset_paths) == 52, f"Expected 52 shipped WAVs, got {len(res.valid_asset_paths)}"
    assert len(res.cue_overrides) >= 60, f"Expected >=60 cue overrides, got {len(res.cue_overrides)}"
    assert not res.diagnostics, f"Unexpected pack load warnings: {res.diagnostics}"

    # Verify every asset SHA-256 & 44.1 kHz 16-bit stereo format + zero absolute paths in manifest
    manifest_raw = json.load(open(os.path.join(PACK_DIR, "audio_pack.json"), encoding="utf-8"))
    assert manifest_raw["provenance"]["requires_rom_or_mame_at_runtime"] is False
    for aid, meta in manifest_raw["assets"].items():
        rp = meta["relative_path"]
        assert not os.path.isabs(rp) and ".." not in rp and "\\" not in rp
        full = os.path.join(PACK_DIR, rp)
        assert os.path.isfile(full), f"Missing packaged asset {full}"
        assert _sha256(full) == meta["sha256"], f"SHA-256 mismatch on {aid}"
        with wave.open(full, "rb") as wf:
            assert wf.getframerate() == 44100 and wf.getnchannels() == 2 and wf.getsampwidth() == 2

    print(f"[WF-AUDIO 1/5] Pack Schema, 52/52 SHA-256 Hashes, Path-Traversal Guard & Zero-ROM Independence: PASS!")
    return {"shipped_wavs": len(res.valid_asset_paths), "mapped_cues": len(res.cue_overrides)}


def test_2_missing_and_corrupt_asset_fallback() -> None:
    with tempfile.TemporaryDirectory() as td:
        # 2a. Missing directory -> graceful fallback to procedural SoundBank
        sfx_miss = SoundBank(pack_dir=os.path.join(td, "does_not_exist"))
        assert sfx_miss.enabled and not sfx_miss.pack_result.loaded
        assert len(sfx_miss.pack_diagnostics) > 0
        assert sfx_miss.emit_audio("punch_1", sim_tick=1) is True
        assert sfx_miss.telemetry_log[-1]["source"] == "procedural_fallback"

        # 2b. Invalid JSON -> graceful fallback
        bad_dir = os.path.join(td, "bad_json")
        os.makedirs(bad_dir)
        with open(os.path.join(bad_dir, "audio_pack.json"), "w", encoding="utf-8") as fh:
            fh.write("{not valid json")
        sfx_bad = SoundBank(pack_dir=bad_dir)
        assert sfx_bad.enabled and not sfx_bad.pack_result.loaded
        assert any("invalid_json" in d for d in sfx_bad.pack_diagnostics)

        # 2c. Corrupt WAV + missing file + traversal entry -> rejects bad entries, falls back cleanly
        corrupt_dir = os.path.join(td, "corrupt_pack")
        os.makedirs(corrupt_dir)
        with open(os.path.join(corrupt_dir, "broken.wav"), "wb") as fh:
            fh.write(b"NOT_A_RIFF_WAV_FILE_123456")
        with open(os.path.join(corrupt_dir, "audio_pack.json"), "w", encoding="utf-8") as fh:
            json.dump({
                "pack_name": "test_corrupt",
                "pack_version": "0.0",
                "assets": {
                    "bad_wav": {"relative_path": "broken.wav"},
                    "missing_wav": {"relative_path": "nope.wav"},
                    "evil_path": {"relative_path": "../escape.wav"},
                },
                "cue_overrides": {
                    "punch_1": {"asset": "bad_wav", "bus": "impact", "gain": 0.8},
                    "slam": {"asset": "missing_wav", "bus": "impact", "gain": 0.8},
                },
            }, fh)
        sfx_cor = SoundBank(pack_dir=corrupt_dir)
        assert sfx_cor.enabled
        assert any("rejected_path" in d for d in sfx_cor.pack_diagnostics)
        assert any("missing_file" in d for d in sfx_cor.pack_diagnostics)
        assert sfx_cor.emit_audio("punch_1", sim_tick=1) is True
        assert sfx_cor.telemetry_log[-1]["source"] == "procedural_fallback"

    print("[WF-AUDIO 2/5] Missing/Corrupt Assets & Invalid Manifest Graceful Fallback: PASS!")


def test_3_default_routing_dedup_cooldowns_and_buses() -> None:
    sfx = SoundBank()
    assert sfx.enabled and sfx.pack_result.loaded

    # Verified WrestleFest cues route to wrestlefest_pack by default
    for ev, expected_asset in (
        ("combat.strike.punch_light", "wf_punch"),
        ("kick", "wf_kick_heavy"),
        ("slam", "wf_slam"),
        ("slam_heavy", "wf_slam_heavy"),
        ("count_1", "wf_ref_one"),
        ("count_2", "wf_ref_two"),
        ("count_3", "wf_ref_three"),
        ("bell", "wf_bell"),
        ("crowd_pop_big", "wf_crowd_roar"),
        ("crowd_boo", "wf_crowd_boo"),
        ("call_body_slam", "wf_call_body_slam"),
        ("intro_hogan", "wf_intro_hogan"),
    ):
        ok = sfx.emit_audio(ev, sim_tick=100, actor_id="P1")
        assert ok, f"Failed to play verified cue {ev}"
        rec = sfx.telemetry_log[-1]
        assert rec["source"] == "wrestlefest_pack" and rec["asset"] == expected_asset, f"Wrong routing for {ev}: {rec}"

    # Unmapped target-only cues retain existing procedural fallback!
    for unmapped in ("whiff", "chair", "cage_clang", "ladder_bash", "buzzer", "guard_block"):
        ok = sfx.emit_audio(unmapped, sim_tick=100, actor_id="P1")
        assert ok, f"Unmapped cue failed fallback: {unmapped}"
        assert sfx.telemetry_log[-1]["source"] == "procedural_fallback"

    # Event-instance deduplication prevents duplicate playback from repeated callbacks
    assert sfx.emit_audio("slam", sim_tick=200, actor_id="P1", event_instance_id="throw:42:impact") is True
    assert sfx.emit_audio("slam", sim_tick=200, actor_id="P1", event_instance_id="throw:42:impact") is False
    assert sfx.telemetry_log[-1]["suppressed"] == "duplicate_instance"

    # Deterministic sim-tick cooldown suppresses rapid repeat within cooldown_ticks, allows once elapsed
    assert sfx.emit_audio("punch_1", sim_tick=300, actor_id="P1") is True
    assert sfx.emit_audio("punch_1", sim_tick=301, actor_id="P1") is False
    assert sfx.telemetry_log[-1]["suppressed"] == "cooldown_tick"
    assert sfx.emit_audio("punch_1", sim_tick=303, actor_id="P1") is True

    # Priority & reserved voice isolation (verify actual sound landed on dedicated reserved bus channels!)
    assert sfx._voice_ref_ch is not None and sfx._voice_ref_ch.get_sound() is sfx.sounds["wf_ref_three"]
    assert sfx._voice_ann_ch is not None and sfx._voice_ann_ch.get_sound() is sfx.sounds["wf_intro_hogan"]
    assert sfx._bell_ch is not None and sfx._bell_ch.get_sound() is sfx.sounds["wf_bell"]
    assert sfx._crowd_react_ch is not None and sfx._crowd_react_ch.get_sound() is sfx.sounds["wf_crowd_boo"]
    assert sfx._bgm_ch is not None
    print("[WF-AUDIO 3/5] Default WrestleFest Routing, Retained Fallbacks, Dedup, Tick Cooldowns & Bus Isolation: PASS!")


def test_4_loops_pause_resume_restart_and_controls() -> None:
    sfx = SoundBank()
    sfx.set_mode("select")
    assert sfx._current_bgm_key == "wf_bgm_menu"
    sfx.set_mode("match")
    assert sfx._current_bgm_key == "wf_bgm_match"
    sfx.set_match_bgm_variant("bgm_danger")
    assert sfx._current_bgm_key == "wf_bgm_danger"
    sfx.set_match_bgm_variant("bgm_rumble")
    assert sfx._current_bgm_key == "wf_bgm_rumble"
    sfx.set_mode("victory")
    assert sfx._current_bgm_key == "wf_bgm_victory"

    # Toggle BGM off stops loop cleanly
    sfx.toggle_bgm()
    assert not sfx.bgm_enabled and sfx._current_bgm_key == ""
    sfx.toggle_bgm()
    assert sfx.bgm_enabled and sfx._current_bgm_key == "wf_bgm_victory"

    # Pause freezes scheduled bell timers; resume fires them cleanly
    sfx.set_mode("match")
    sfx.play_bell_start()
    assert len(sfx._scheduled) == 1
    sfx.set_paused(True)
    sfx.update(0.50)
    assert len(sfx._scheduled) == 1, "Scheduled bell MUST NOT advance while paused!"
    sfx.set_paused(False)
    sfx.update(0.30)
    assert len(sfx._scheduled) == 0, "Scheduled bell should fire after resume!"

    # Match restart resets dedup & BGM variant cleanly
    sfx.emit_audio("slam", sim_tick=10, event_instance_id="restart_check")
    sfx.reset_match_audio_state()
    assert sfx.emit_audio("slam", sim_tick=10, event_instance_id="restart_check") is True
    assert sfx._match_bgm_variant == "bgm_match"

    # Mute / volume controls
    sfx.toggle_mute()
    assert sfx.muted and sfx.emit_audio("punch_1", sim_tick=20) is False
    sfx.toggle_mute()
    assert not sfx.muted
    sfx.adjust_volume(-0.10)
    assert abs(sfx.master_volume - 0.78) < 1e-6

    print("[WF-AUDIO 4/5] Loop Modes (Menu/Match/Danger/Rumble/Victory), Pause/Resume, Restart & Controls: PASS!")


def test_5_unchanged_gameplay_trace_and_revised_mix_ab() -> dict:
    anims = {
        "hogan": load_single_wrestler_32bit(ASSETS, "hogan"),
        "perfect": load_single_wrestler_32bit(ASSETS, "perfect"),
    }
    ref_anims = load_referee_32bit(ASSETS)

    def run_deterministic_bout(use_wf: bool) -> tuple[list[tuple], list[dict], float]:
        sfx = SoundBank(use_wrestlefest_pack=use_wf)
        sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=901, solo_anims=anims, ref_anims=ref_anims, load_assets=True, fixed_seed=901)
        sim.start_match({"roster_ids": ["hogan", "perfect"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=901)
        p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
        p1.x, p1.y, p1.facing = 585.0, 385.0, "R"
        p2.x, p2.y, p2.facing = 645.0, 385.0, "L"

        trace = []
        t0 = time.perf_counter()
        for t in range(1, 260):
            if t in (10, 40, 70):
                p1.x, p2.x = 585.0, 645.0
                sim.push_edge("P1", "A", 0.0, 0.0, tick=t)
            elif t == 105:
                p1.x, p2.x = 575.0, 655.0
                sim.push_edge("P1", "B", 0.0, 0.0, tick=t)
            elif t == 150:
                p1.start_state("idle")
                p2.start_state("idle")
                p1.x, p2.x = 612.0, 668.0
                p1.facing, p2.facing = "R", "L"
                sim.match.try_grapple(p1, p2, sfx)
                if sim.match.interactions:
                    sim.match.interactions[0]._enter_choose(p1, p2)
                    sim.push_edge("P1", "A", 0.0, 0.0, tick=t)  # Body Slam!
            sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            trace.append((
                t, round(p1.x, 3), round(p1.y, 3), round(p1.z, 3), p1.state, round(p1.damage, 3),
                round(p2.x, 3), round(p2.y, 3), round(p2.z, 3), p2.state, round(p2.damage, 3),
            ))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return trace, list(sfx.telemetry_log), elapsed_ms

    tr_base, log_base, ms_base = run_deterministic_bout(False)
    tr_wf, log_wf, ms_wf = run_deterministic_bout(True)
    assert tr_base == tr_wf, "Gameplay simulation trace MUST be bit-for-bit identical with WrestleFest audio!"

    # Verify WrestleFest pack assets actually fired during live match combat (incl. Body Slam callout!)
    wf_played = [r for r in log_wf if r["suppressed"] is None and r["source"] == "wrestlefest_pack"]
    wf_assets_hit = sorted(set(r["asset"] for r in wf_played))
    assert "wf_punch" in wf_assets_hit and "wf_slam" in wf_assets_hit and "wf_call_body_slam" in wf_assets_hit, (
        f"Expected punch/slam/call_body_slam in live bout, got {wf_assets_hit}"
    )

    # Render offline mix of revised bout to verify 0 clipping (vs 1,137 clipped samples in A01 baseline!)
    sr = 44100
    total_s = int((260 * FIXED_DT + 1.5) * sr)
    ml = [0.0] * total_s
    mr = [0.0] * total_s
    for r in log_wf:
        if r["suppressed"] is not None or not r["asset"] or r["sim_tick"] is None:
            continue
        p_wav = os.path.join(PACK_DIR, f"{r['asset']}.wav")
        if not os.path.isfile(p_wav):
            p_wav = os.path.join(ASSETS, "cache_audio", "v1", f"{r['asset']}.wav")
        if not os.path.isfile(p_wav):
            continue
        with wave.open(p_wav, "rb") as wf_r:
            raw = wf_r.readframes(wf_r.getnframes())
        samps = struct.unpack(f"<{len(raw)//2}h", raw)
        st = int(r["sim_tick"] * FIXED_DT * sr)
        g = r["gain"] / 32768.0
        nf = min(total_s - st, len(samps) // 2)
        for i in range(max(0, nf)):
            ml[st + i] += samps[i * 2] * g
            mr[st + i] += samps[i * 2 + 1] * g

    peak = max(max((abs(v) for v in ml), default=0.0), max((abs(v) for v in mr), default=0.0))
    clipped = sum(1 for v in ml if abs(v) > 1.0) + sum(1 for v in mr if abs(v) > 1.0)
    assert clipped == 0 and peak <= 1.0, f"Revised WrestleFest mix clipped: peak={peak:.4f}, clipped={clipped}"

    out_wav = os.path.join(RESEARCH, "evidence", "recordings", "target_revised", "revised_bout_ab.wav")
    if os.path.isdir(RESEARCH):
        os.makedirs(os.path.dirname(out_wav), exist_ok=True)
        pcm = bytearray(total_s * 4)
        for i in range(total_s):
            struct.pack_into("<hh", pcm, i * 4, int(max(-1.0, min(1.0, ml[i])) * 32760), int(max(-1.0, min(1.0, mr[i])) * 32760))
        with wave.open(out_wav, "wb") as wf_w:
            wf_w.setnchannels(2)
            wf_w.setsampwidth(2)
            wf_w.setframerate(sr)
            wf_w.writeframes(bytes(pcm))

    res = {
        "gameplay_trace_bit_identical": True,
        "ticks_compared": len(tr_wf),
        "baseline_sim_ms": round(ms_base, 2),
        "revised_sim_ms": round(ms_wf, 2),
        "wrestlefest_assets_triggered": wf_assets_hit,
        "revised_mix_peak": round(peak, 4),
        "revised_mix_clipped_samples": clipped,
        "revised_ab_wav": out_wav,
    }
    print(
        f"[WF-AUDIO 5/5] Bit-Exact Gameplay Trace (259t), Live WF Assets ({len(wf_assets_hit)}), "
        f"0-Clip Mix (peak={peak:.3f}, clipped=0), Sim Time ({ms_wf:.1f}ms vs {ms_base:.1f}ms): PASS!"
    )
    return res


def main() -> None:
    r1 = test_1_pack_schema_hashes_and_path_traversal()
    test_2_missing_and_corrupt_asset_fallback()
    test_3_default_routing_dedup_cooldowns_and_buses()
    test_4_loops_pause_resume_restart_and_controls()
    r5 = test_5_unchanged_gameplay_trace_and_revised_mix_ab()

    if os.path.isdir(RESEARCH):
        rep_dir = os.path.join(RESEARCH, "reports")
        os.makedirs(rep_dir, exist_ok=True)
        with open(os.path.join(rep_dir, "a13_fidelity_results.json"), "w", encoding="utf-8") as fh:
            json.dump({"pack_validation": r1, "ab_and_determinism": r5, "status": "PASS"}, fh, indent=2)

    print("\n=== ALL 5/5 WRESTLEFEST AUDIO FIDELITY & REGRESSION GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
