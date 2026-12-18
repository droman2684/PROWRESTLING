"""WRC17 gate: Broadcast Audio Overhaul (Silent-Booth Ticker, 5x Commentary Variety, 14 Entrance Themes).

Checks:
  1. WRC17.1  Silent-booth mode: zero baked SAPI/AI TTS voices load or play; optional human
              voice_override WAVs remain supported.
  2. WRC17.2  Every EVENT_LINES key has >= 6 variations; throw calls and match-psychology triggers
              (clock milestones, repeat finisher kick-out, gassed exhaustion) fire cleanly;
              live match ticker repetition stays < 15%.
  3. WRC17.3  All 14 entrance theme clusters exist, meet loudness/peak/duration specs, cover all
              36 legends, and the anti-repeat guard prevents back-to-back duplicate entrance themes.
"""
from __future__ import annotations

import os
import sys
import tempfile
import wave
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FPSPW_USER_DIR", tempfile.mkdtemp(prefix="fpspw_wrc17_"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _check_silent_booth() -> None:
    import voice_bank as VB
    check(VB.USE_BAKED_TTS is False, "USE_BAKED_TTS is False (no AI/SAPI voices)")
    vb = VB.VoiceBank()
    check(len(vb) == 0, f"default VoiceBank loads 0 baked TTS clips (got {len(vb)})")
    parts = VB.pieces("OH MY GOODNESS!! {a} CONNECTS WITH {move}!!", {"a": "HULK HOGAN", "move": "ATOMIC LEG DROP"})
    check(vb.line("pbp", parts) is None, "silent-booth VoiceBank returns None for baked scripts")


def _check_commentary_depth_and_match_audit() -> None:
    import commentary as CM
    import play3d
    import present_voice as PV

    thin = {k: len(v) for k, v in CM.EVENT_LINES.items() if len(v) < 6}
    check(not thin, f"all {len(CM.EVENT_LINES)} commentary events have >= 6 variations (thin={thin})")
    for req in ("throw_suplex", "throw_slam", "throw_ddt", "throw_strike_big",
                "clock_milestone", "second_finisher_kickout", "gassed_warning"):
        check(req in CM.EVENT_LINES and len(CM.EVENT_LINES[req]) >= 6, f"new event '{req}' has >= 6 lines")

    # Non-repeating picker cycles entire pool before any repeat
    eng = CM.CommentaryEngine()
    seen = []
    for _ in range(6):
        eng._event_cd.clear()
        eng.current = None
        eng.trigger("reversal", a="BRET HART", b="SHAWN MICHAELS", priority=70)
        seen.append(eng.current.text)
    check(len(set(seen)) == 6, f"6 consecutive reversal calls are all unique ({len(set(seen))}/6)")

    # Throw classifier maps common moves to throw_* buckets
    eng.reset()
    check(eng.trigger_throw("VERTICAL SUPLEX", a="BRET HART", b="MR. PERFECT"), "trigger_throw fires for suplex")
    eng._event_cd.clear(); eng.current = None
    check(eng.trigger_throw("BODY SLAM", a="HULK HOGAN", b="VADER"), "trigger_throw fires for slam")
    eng._event_cd.clear(); eng.current = None
    check(eng.trigger_throw("DDT", a="JAKE ROBERTS", b="TED DIBIASE"), "trigger_throw fires for DDT")
    eng._event_cd.clear(); eng.current = None
    check(eng.trigger_throw("RUNNING CLOTHESLINE", a="ULTIMATE WARRIOR", b="MACHO MAN"), "trigger_throw fires for big strike")

    # Live seeded match audit: < 15% duplicate commentary lines and 0 TTS lines voiced
    sim, sfx = play3d.make_match("bret", "hbk", 1011, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    still = (0.0, 0.0, False)
    dt = 1.0 / 60.0
    for _ in range(60 * 60 * 7):
        sim.step_fixed_tick(sim.clock.tick + 1, still, still, sfx)
        sim.clock.tick += 1
        PV.tick(sim, sfx, dt, commentary=True)
        if getattr(sim.match, "is_victory", False):
            break
    voiced_n = len(PV.state(sim).player.spoken)
    hist = [txt for _spk, txt in sim.commentary.history]
    check(voiced_n == 0, f"live match voiced 0 TTS lines (got {voiced_n})")
    check(len(hist) >= 12, f"live match generated rich commentary ticker ({len(hist)} lines)")
    dup_rate = (len(hist) - len(set(hist))) / float(max(1, len(hist)))
    check(dup_rate < 0.15, f"live match commentary duplicate rate {dup_rate:.1%} (< 15%)")


def _check_entrance_themes() -> None:
    import audio3d
    import roster

    check(len(audio3d.THEME_CLUSTERS) == 14, f"14 distinct entrance theme clusters ({len(audio3d.THEME_CLUSTERS)})")
    for stem in audio3d.THEME_CLUSTERS:
        p = ROOT / "assets" / "music" / f"{stem}.wav"
        check(p.exists(), f"music asset exists: {p.name}")
        if p.exists():
            with wave.open(str(p)) as w:
                secs = w.getnframes() / float(w.getframerate())
                x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            peak = float(np.abs(x).max())
            rms = float(np.sqrt((x ** 2).mean()))
            check(18.0 <= secs <= 55.0 and 0.30 < peak <= 0.95 and rms > 0.05,
                  f"{stem}: {secs:.1f}s, peak {peak:.2f}, rms {rms:.2f}")

    # Every one of the 36 live legends maps to a cluster
    lids = list(roster.three_d_ids())
    unmapped = [lid for lid in lids if lid not in audio3d.LEGEND_THEME_CLUSTER]
    check(not unmapped, f"all {len(lids)} 3D legends mapped to theme clusters (unmapped={unmapped})")

    # Anti-repeat guard prevents back-to-back repeats for same-cluster matchups
    for a, b in (("hogan", "duggan"), ("vader", "bambam"), ("bret", "owen"), ("hbk", "macho")):
        audio3d.set_entrance_theme(None)
        t1 = audio3d.set_entrance_theme(a)
        t2 = audio3d.set_entrance_theme(b)
        check(t1 and t2 and t1 != t2, f"anti-repeat guard: {a} ({t1}) vs {b} ({t2})")
    audio3d.set_entrance_theme(None)


def main() -> int:
    _check_silent_booth()
    _check_commentary_depth_and_match_audit()
    _check_entrance_themes()
    print(f"\nWRC17 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
