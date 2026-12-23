"""WRC37 gate: the arcade's own music. Whole tunes with sample-exact loops, one a match in the arcade's
order, the fifth for a title match, and the closing tune on the last stretch of the clock."""
from __future__ import annotations

import os
import struct
import sys
import wave
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402

import audio3d  # noqa: E402
import audio_mix  # noqa: E402
import bake_arcade_music as B  # noqa: E402
import my_media  # noqa: E402

BAD = []


def check(ok, what):
    print(("  PASS " if ok else "  FAIL ") + what)
    if not ok:
        BAD.append(what)


def files():
    for name, (_cmd, about, rms) in B.TUNES.items():
        path = B.OUT / f"{name}.wav"
        with wave.open(str(path)) as w:
            n, sr = w.getnframes(), w.getframerate()
            x = np.frombuffer(w.readframes(n), "<i2") / 32768.0
        raw = path.read_bytes()
        at = raw.index(b"smpl") + 8 + 36
        _id, _kind, a, b, _f, count = struct.unpack("<6I", raw[at:at + 24])
        turn = (b + 1 - a) / sr
        check(abs(turn - about) < 0.002 and count == 0 and b == n - 1, f"{name}: one round is {turn:.3f} s (arcade {about})")
        # the seam: what follows the loop's end is what led into its start
        k = sr // 200
        jump, usual = abs(x[a] - x[b]), float(np.abs(np.diff(x[a:a + 4 * sr])).max())
        check(jump <= usual and np.abs(x[b - k:b + 1] - x[a - k - 1:a]).max() < 0.05, f"{name}: the loop closes without a click")
        level = float(np.sqrt((x * x).mean()))
        check(0.85 * rms < level < 1.1 * rms and np.abs(x).max() < 0.99, f"{name}: level {level:.3f}")


def played():
    mix = dict(audio_mix.DEFAULTS)
    audio_mix.cached = lambda: mix
    my_media.match_songs = lambda: []
    now = lambda: Path(audio3d._playlist[0]).stem           # noqa: E731
    check(audio3d.match_style() == "ARCADE", "nothing chosen: matches play the arcade's music")
    audio3d._arcade_n = -1
    got = []
    for _ in range(6):
        audio3d.new_match_music()
        got.append(now())
    check(got == list(audio3d.ARCADE_TRACKS) + ["arcade_match_1"], "one tune a match, in the arcade's order")
    audio3d.new_match_music(title=True)
    check(now() == "arcade_match_5", "a title match has the arcade's title match tune")
    audio3d.match_clock(200.0)
    a = now()
    audio3d.match_clock(201.0)
    check(a == "arcade_match_5" and now() == "arcade_final", "no time limit: the closing tune after 200 s")
    audio3d.new_match_music()
    audio3d.match_clock(499.0, 600.0)
    a = now()
    audio3d.match_clock(500.0, 600.0)
    check(a == "arcade_match_2" and now() == "arcade_final", "ten minute limit: the closing tune at 8:20")
    for scene, want in (("menu", "arcade_select"), ("title", "arcade_title"), ("victory", "wf_bgm_victory")):
        check(Path(audio3d._music_path(scene)).stem == want, f"{scene}: {want}")
    mix["match_music"] = "ROCK"
    audio3d.new_match_music(3)
    audio3d.match_clock(900.0)
    check(len(audio3d._playlist) == 4 and now() in audio3d.MATCH_TRACKS, "ROCK can still be chosen, and keeps playing")


if __name__ == "__main__":
    files()
    played()
    print(f"WRC37 GATE: {'ALL CHECKS PASSED' if not BAD else f'{len(BAD)} FAILURE(S)'}")
    sys.exit(1 if BAD else 0)
