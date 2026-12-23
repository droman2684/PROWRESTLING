"""WRC37.1: the arcade's own tunes, whole: WWF WrestleFest recorded in MAME, cut at their real loop points.

    .venv\\Scripts\\python.exe tools/bake_arcade_music.py --mame "<folder>\\mame.exe" --roms <folder>   # record and cut
    .venv\\Scripts\\python.exe tools/bake_arcade_music.py --takes <folder>                             # cut old takes

Each tune is asked for on the game's sound latch (0x14000C) with everything else held back, three minutes a
take. The files hold the first INTRO_S seconds, then one full round with its loop marked in the WAV ("smpl"),
so an opening that is only played once is only played once. Needs no ROM or MAME at run time.
"""
from __future__ import annotations

import argparse
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "music"
SR = 44100
INTRO_S = 8.0
BOOT, TAKE = 700, 10400              # frames before the tune is asked for, and recorded after it
# file -> (sound command, one round in s, loudness RMS)
TUNES = {
    "arcade_match_1": (0x04, 33.3947, 0.13), "arcade_match_2": (0x0A, 56.2436, 0.13),
    "arcade_match_3": (0x0C, 58.0012, 0.13), "arcade_match_4": (0x0F, 75.5774, 0.13),
    "arcade_match_5": (0x06, 49.2132, 0.13), "arcade_final": (0x0B, 48.4442, 0.13),
    "arcade_select": (0x03, 35.5917, 0.073), "arcade_title": (0x01, 59.7772, 0.095),
}
LUA = """
local cmd, boot, take = tonumber(os.getenv("WF_CMD")), %d, %d
local m = manager.machine
local sp = m.devices[":maincpu"].spaces["program"]
local f, own = 0, false
TAP = sp:install_write_tap(0x14000C, 0x14000D, "own", function(o, d, k) if not own then return 0x3120 end end)
local function send(v) own = true; sp:write_u16(0x14000C, 0x3100 | v); own = false end
SUB = emu.add_machine_frame_notifier(function()
  f = f + 1
  if f == boot - 15 then send(0) elseif f == boot - 12 then send(0x20) elseif f == boot then send(cmd) end
  if f >= boot + take then m:exit() end
end)
""" % (BOOT, TAKE)


def record(mame: Path, roms: Path, folder: Path) -> None:
    lua = folder / "take.lua"
    lua.write_text(LUA, encoding="utf-8")
    jobs = [(cmd, folder / f"{cmd:02x}.wav") for cmd, _, _ in TUNES.values()]
    for i in range(0, len(jobs), 4):                         # four at a time
        run = [subprocess.Popen(
            [str(mame), "wwfwfest", "-noreadconfig", "-rompath", str(roms), "-cfg_directory", str(folder),
             "-nvram_directory", str(folder / f"nv{cmd:02x}"), "-video", "none", "-sound", "none", "-nothrottle",
             "-skip_gameinfo", "-samplerate", "48000", "-autoboot_delay", "0", "-autoboot_script", str(lua),
             "-wavwrite", str(wav)], env=dict(os.environ, WF_CMD=str(cmd)), cwd=folder) for cmd, wav in jobs[i:i + 4]]
        for p in run:
            if p.wait(timeout=300):
                raise SystemExit("MAME stopped with an error")


def read(path: Path) -> tuple[np.ndarray, int]:
    import wave
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768.0
        return x.reshape(-1, w.getnchannels()).mean(1), w.getframerate()


def period(x: np.ndarray, sr: int, i0: int, about: float) -> int:
    """One round to the sample: the lag at which four one-second windows come round again."""
    best, out = -1.0, int(round(about * sr))
    for s in (10, 20, 30, 45):
        i, pad = i0 + s * sr, sr // 50
        w, y = x[i:i + sr], x[i + int(about * sr) - pad:i + int(about * sr) + sr + pad]
        cc = np.fft.irfft(np.fft.rfft(y, 1 << 17) * np.conj(np.fft.rfft(w, 1 << 17)), 1 << 17)[:2 * pad]
        q = int(np.argmax(cc))
        r = cc[q] / np.sqrt((w * w).sum() * (y[q:q + sr] ** 2).sum() + 1e-12)
        if r > best:
            best, out = r, int(about * sr) - pad + q
    if best < 0.8:
        raise SystemExit(f"the tune does not come round after {about} s (best match {best:.2f})")
    return out


def cut(take: Path, about: float, rms: float) -> tuple[np.ndarray, int]:
    """-> (samples at SR, loop start)."""
    x, sr = read(take)
    i0 = max(0, int(np.argmax(np.abs(x) > 0.004 * np.ptp(x) / 0.4)) - sr // 200)
    n, head = period(x, sr, i0, about), int(INTRO_S * sr)
    y = x[i0:i0 + head + n].copy()
    f = sr // 50                                              # the last 20 ms run into the loop's own lead-in
    k = np.linspace(0.0, 1.0, f)
    y[-f:] = y[-f:] * (1.0 - k) + y[head - f:head] * k
    m = int(round(len(y) * SR / sr))                          # 48 kHz to SR
    pad = np.concatenate([y, y[head:head + sr]])
    t = np.arange(m) * (len(y) / m)
    spec = np.fft.rfft(pad)
    spec[int(len(spec) * SR / sr * 0.985):] = 0.0             # nothing above the new Nyquist
    y = np.interp(t, np.arange(len(pad)), np.fft.irfft(spec, len(pad)))
    y -= y.mean()
    g = min(rms / np.sqrt((y * y).mean()), 0.97 / np.abs(y).max())
    return y * g, int(round(head * SR / sr))


def write(path: Path, y: np.ndarray, loop: int) -> None:
    data = (np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    fmt = struct.pack("<HHIIHH", 1, 1, SR, SR * 2, 2, 16)
    smpl = struct.pack("<9I", 0, 0, 10 ** 9 // SR, 60, 0, 0, 0, 1, 0) + struct.pack("<6I", 0, 0, loop, len(y) - 1, 0, 0)
    body = b"WAVE" + b"".join(k + struct.pack("<I", len(b)) + b for k, b in ((b"fmt ", fmt), (b"smpl", smpl), (b"data", data)))
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mame", type=Path)
    ap.add_argument("--roms", type=Path)
    ap.add_argument("--takes", type=Path)
    a = ap.parse_args()
    if not a.takes and not (a.mame and a.roms):
        ap.error("give --takes, or --mame and --roms")
    with tempfile.TemporaryDirectory() as tmp:
        takes = a.takes or Path(tmp)
        if a.mame:
            record(a.mame, a.roms, takes)
        for name, (cmd, about, rms) in TUNES.items():
            y, loop = cut(takes / f"{cmd:02x}.wav", about, rms)
            write(OUT / f"{name}.wav", y, loop)
            print(f"{name}: {len(y) / SR:.1f} s, round {(len(y) - loop) / SR:.3f} s, rms {np.sqrt((y * y).mean()):.3f}, peak {np.abs(y).max():.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
