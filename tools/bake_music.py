"""WRC9.3 / 10.1: bake the game's original music (procedural synthesis, at build time).

    python tools/bake_music.py             # write assets/music/*.wav
    python tools/bake_music.py match_drive # only that one

One entrance theme per wrestler archetype (powerhouse, technician, showstopper, brawler, dirty heel),
plus the original title, menu and victory music. Each track is synthesized from scratch with numpy: a drum
machine (kick, snare, hats, crash), a bass line, distorted power-chord guitar and a lead melody
built from a seeded motif. Tempo, key, scale, chord progression, groove and instruments differ per
archetype. 22.05 kHz mono 16-bit WAV, streamed by audio3d.music().
"""
from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "music"
SR = 22050
TARGET_RMS = 0.13

MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)
MIXO = (0, 2, 4, 5, 7, 9, 10)
PHRYG = (0, 1, 3, 5, 7, 8, 10)

# name: bpm, root midi, scale, progression (semitones from root, one chord per bar), groove, lead wave,
#       bars, seed, swing, drum density, optional extra timbre ("bell" | "brass" | "toms" | "organ")
TRACKS = {
    # Legacy 5 archetype themes (retained for fallback & CAW defaults)
    "theme_powerhouse":       dict(bpm=88,  root=40, scale=MINOR, prog=(0, 0, -2, -4),  groove="heavy",   lead="saw",    bars=16, seed=11,  swing=0.0,  dens=0.6),
    "theme_technician":       dict(bpm=128, root=45, scale=MIXO,  prog=(0, 5, 7, 5),    groove="drive",   lead="square", bars=16, seed=23,  swing=0.0,  dens=0.9),
    "theme_showstopper":      dict(bpm=140, root=47, scale=MAJOR, prog=(0, 7, 9, 5),    groove="anthem",  lead="saw",    bars=16, seed=37,  swing=0.0,  dens=1.0),
    "theme_brawler":          dict(bpm=156, root=43, scale=MINOR, prog=(0, 5, 3, 5),    groove="punk",    lead="square", bars=16, seed=41,  swing=0.0,  dens=1.0),
    "theme_dirty_heel":       dict(bpm=100, root=38, scale=PHRYG, prog=(0, 1, 0, -2),   groove="shuffle", lead="saw",    bars=16, seed=53,  swing=0.33, dens=0.7),
    # WRC17.3: 14 distinct entrance theme clusters across the 36 legends
    "theme_patriotic_rock":   dict(bpm=126, root=45, scale=MAJOR, prog=(0, 5, 7, 0),    groove="anthem",  lead="saw",    bars=16, seed=101, swing=0.0,  dens=0.95, fx="brass"),
    "theme_gothic_bell":      dict(bpm=74,  root=36, scale=MINOR, prog=(0, 0, -4, -5),  groove="heavy",   lead="tri",    bars=12, seed=107, swing=0.0,  dens=0.45, fx="bell"),
    "theme_monster_industrial": dict(bpm=84, root=35, scale=PHRYG, prog=(0, 1, 0, -2),  groove="heavy",   lead="saw",    bars=14, seed=113, swing=0.0,  dens=0.80),
    "theme_hart_rock":        dict(bpm=134, root=43, scale=MINOR, prog=(0, 3, 5, 7),    groove="drive",   lead="saw",    bars=16, seed=127, swing=0.0,  dens=0.95),
    "theme_regal_brass":      dict(bpm=112, root=48, scale=MAJOR, prog=(0, 7, 5, 7),    groove="fanfare", lead="tri",    bars=14, seed=131, swing=0.0,  dens=0.65, fx="brass"),
    "theme_neon_glam":        dict(bpm=138, root=49, scale=MAJOR, prog=(0, 9, 5, 7),    groove="anthem",  lead="square", bars=16, seed=137, swing=0.0,  dens=1.0),
    "theme_warrior_thrash":   dict(bpm=164, root=41, scale=MINOR, prog=(0, 3, 5, 3),    groove="punk",    lead="saw",    bars=20, seed=149, swing=0.0,  dens=1.0),
    "theme_heavy_metal":      dict(bpm=122, root=38, scale=MINOR, prog=(0, -2, -4, -2), groove="drive",   lead="saw",    bars=16, seed=157, swing=0.0,  dens=0.95),
    "theme_sleaze_strut":     dict(bpm=104, root=42, scale=MIXO,  prog=(0, 5, 0, 7),    groove="shuffle", lead="tri",    bars=14, seed=163, swing=0.35, dens=0.75),
    "theme_southern_brawl":   dict(bpm=118, root=40, scale=MIXO,  prog=(0, 0, 5, 7),    groove="drive",   lead="square", bars=16, seed=173, swing=0.18, dens=0.85),
    "theme_sinister_stalk":   dict(bpm=94,  root=37, scale=PHRYG, prog=(0, 1, 3, 1),    groove="shuffle", lead="tri",    bars=14, seed=179, swing=0.15, dens=0.60, fx="organ"),
    "theme_honky_rockabilly": dict(bpm=148, root=45, scale=MAJOR, prog=(0, 0, 5, 7),    groove="shuffle", lead="square", bars=18, seed=191, swing=0.32, dens=0.90),
    "theme_tribal_drums":     dict(bpm=136, root=41, scale=MINOR, prog=(0, 0, -2, 0),   groove="drive",   lead="tri",    bars=16, seed=197, swing=0.0,  dens=1.0,  fx="toms"),
    "theme_latin_hero":       dict(bpm=132, root=47, scale=MIXO,  prog=(0, 5, 7, 5),    groove="anthem",  lead="saw",    bars=16, seed=211, swing=0.12, dens=0.95, fx="brass"),
    # WRC10.1: original title, menu and victory music (MENU MUSIC: ORIGINAL in Settings)
    "title":                  dict(bpm=132, root=40, scale=MINOR, prog=(0, -4, -2, -7), groove="anthem",  lead="saw",    bars=16, seed=61,  swing=0.0,  dens=1.0),
    "menu":                   dict(bpm=108, root=45, scale=MINOR, prog=(0, -4, -2, -5), groove="light",   lead="square", bars=16, seed=71,  swing=0.0,  dens=0.5),
    # WRC34: music under the match: over a minute each, a new riff every 8 bars, the melody only now and then
    "match_drive":            dict(bpm=124, root=40, scale=MINOR, prog=(0, 0, 3, 5),    groove="drive",   lead="tri",    bars=40, seed=307, swing=0.0,  dens=0.7, long=True),
    "match_groove":           dict(bpm=102, root=42, scale=MIXO,  prog=(0, 5, 0, 7),    groove="shuffle", lead="tri",    bars=32, seed=311, swing=0.28, dens=0.7, long=True),
    "match_stomp":            dict(bpm=92,  root=38, scale=MINOR, prog=(0, -2, -4, -2), groove="heavy",   lead="tri",    bars=28, seed=313, swing=0.0,  dens=0.6, long=True),
    "match_rush":             dict(bpm=144, root=43, scale=MINOR, prog=(0, -4, -2, 3),  groove="anthem",  lead="tri",    bars=44, seed=317, swing=0.0,  dens=0.8, long=True),
    "victory":                dict(bpm=120, root=48, scale=MAJOR, prog=(0, 5, 7, 0),    groove="fanfare", lead="saw",    bars=6,  seed=83,  swing=0.0,  dens=0.8),
}


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12.0)


def env(n: int, a: float, d: float, s: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4))
    return e * (s + (1 - s) * np.exp(-t / max(d, 1e-4)))


def osc(kind: str, f: float, n: int, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    p = (f * t + phase) % 1.0
    if kind == "saw":
        return 2 * p - 1
    if kind == "square":
        return np.where(p < 0.5, 1.0, -1.0)
    if kind == "tri":
        return 4 * np.abs(p - 0.5) - 1
    return np.sin(2 * np.pi * p)


def lowpass(x: np.ndarray, cut: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):          # one-pole; fine for these lengths
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lp_fast(x: np.ndarray, cut: float, passes: int = 2) -> np.ndarray:
    """Moving-average low-pass (vectorized), good enough for tone shaping."""
    k = max(1, int(SR / max(cut, 1.0) / 2))
    ker = np.ones(k) / k
    for _ in range(passes):
        x = np.convolve(x, ker, mode="same")
    return x


def add(buf: np.ndarray, i: int, x: np.ndarray, g: float = 1.0) -> None:
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += g * x[: j - i]


def kick(n=None):
    n = n or int(0.32 * SR)
    t = np.arange(n) / SR
    f = 46 + 90 * np.exp(-t / 0.035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12) * 1.1


def snare(rng):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n)
    noise = noise - lp_fast(noise, 900, 1)
    return (0.75 * noise * np.exp(-t / 0.06) + 0.45 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05))


def hat(rng, open_=False):
    n = int((0.18 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n)
    noise = noise - lp_fast(noise, 5000, 1)
    return noise * np.exp(-t / (0.06 if open_ else 0.015)) * 0.35


def crash(rng):
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n)
    noise = noise - lp_fast(noise, 3500, 1)
    return noise * np.exp(-t / 0.45) * 0.4


def power_chord(root_m: float, n: int, drive: float, kind="saw") -> np.ndarray:
    x = sum(osc(kind, hz(root_m + iv), n, ph) * g for iv, ph, g in ((0, 0.0, 1.0), (7, 0.31, 0.8), (12, 0.57, 0.55),
                                                                   (0.08, 0.13, 0.5)))
    x = np.tanh(drive * x) / np.tanh(drive)
    return lp_fast(x, 3200, 1)


def build(name: str, spec: dict) -> np.ndarray:
    rng = np.random.default_rng(spec["seed"])
    beat = 60.0 / spec["bpm"]
    bar = 4 * beat
    bars = spec["bars"]
    n_total = int((bars * bar + 1.5) * SR)
    drums = np.zeros(n_total)
    bass = np.zeros(n_total)
    gtr = np.zeros(n_total)
    lead = np.zeros(n_total)
    pad = np.zeros(n_total)
    g = spec["groove"]
    root = spec["root"]
    sc = spec["scale"]
    sw = spec["swing"]
    S = lambda t: int(t * SR)  # noqa: E731

    def eighth_t(b0, k):          # k-th eighth in the bar, with swing on the off-beats
        return b0 + (k // 2) * beat + (k % 2) * beat * (0.5 + sw * 0.5)

    # a motif of 8 eighths in scale degrees, repeated with variation (AABA')
    motif = list(rng.choice([0, 2, 4, 4, 7, 5, 3, 1], size=8))
    rests = rng.random(8) < (0.35 if g in ("heavy", "shuffle") else 0.18)
    for b in range(bars):
        b0 = b * bar
        chord = root + spec["prog"][b % len(spec["prog"])]
        intro = b < 2 and name != "victory"
        long_ = bool(spec.get("long"))
        if long_ and b and b % 8 == 0:        # a new riff, so a long match does not hear one phrase over and over
            motif = list(rng.choice([0, 2, 4, 4, 7, 5, 3, 1], size=8))
            rests = rng.random(8) < 0.45
        sparse = long_ and (b // 4) % 5 == 3  # four bars of drums and bass alone
        if b % 4 == 0 and b >= 2:
            add(drums, S(b0), crash(rng), 0.9)
        fx_kind = spec.get("fx")
        if fx_kind == "bell" and b % 4 == 0:
            bn = int(2.4 * SR)
            bt = np.arange(bn) / SR
            f0 = hz(chord + 12)
            bell = (np.sin(2 * np.pi * f0 * bt) * np.exp(-bt / 1.1)
                    + 0.55 * np.sin(2 * np.pi * f0 * 2.0 * bt) * np.exp(-bt / 0.7)
                    + 0.30 * np.sin(2 * np.pi * f0 * 2.76 * bt) * np.exp(-bt / 0.4))
            add(pad, S(b0), bell, 0.55)
        elif fx_kind in ("brass", "organ") and b >= 1:
            pn = S(bar * 0.92)
            for iv in (0, 7, 12, 16 if (fx_kind == "brass" and 4 in sc) else 15):
                wkind = "saw" if fx_kind == "brass" else "tri"
                t_p = lp_fast(osc(wkind, hz(chord + 12 + iv), pn), 1800 if fx_kind == "brass" else 1100, 1)
                add(pad, S(b0), t_p * env(pn, 0.06, 1.2, 0.55), 0.14)
        elif fx_kind == "toms":
            for k in (0, 2, 3, 5, 6):
                tn = int(0.18 * SR)
                tt = np.arange(tn) / SR
                tf = (118 if k in (0, 3) else 86) + 45 * np.exp(-tt / 0.03)
                tom = np.sin(2 * np.pi * np.cumsum(tf) / SR) * np.exp(-tt / 0.09)
                add(drums, S(eighth_t(b0, k)), tom, 0.65)
        # drums
        for k in range(8):
            t = eighth_t(b0, k)
            if g in ("punk", "drive", "anthem", "fanfare"):
                if k in (0, 4) or (g == "punk" and k in (0, 2, 4, 6)) or (g == "drive" and k == 5):
                    add(drums, S(t), kick())
                if k in (2, 6):
                    add(drums, S(t), snare(rng), 0.9)
                add(drums, S(t), hat(rng, open_=(k == 7 and g == "anthem")), 0.8 * spec["dens"])
            elif g == "heavy":
                if k in (0, 3, 5) or (b % 2 and k == 6):
                    add(drums, S(t), kick(), 1.15)
                if k == 4:
                    add(drums, S(t), snare(rng), 1.0)
                if k % 2 == 0:
                    add(drums, S(t), hat(rng), 0.6)
            elif g == "shuffle":
                if k in (0, 3, 5):
                    add(drums, S(t), kick())
                if k in (2, 6):
                    add(drums, S(t), snare(rng), 0.85)
                add(drums, S(t), hat(rng), 0.55)
            elif g == "light":
                if k in (0, 5):
                    add(drums, S(t), kick(), 0.7)
                if k in (2, 6):
                    add(drums, S(t), snare(rng), 0.45)
                add(drums, S(t), hat(rng), 0.4)
        if intro and g != "light":
            continue                      # two bars of drums, then everyone comes in
        # bass: root eighths (heavy: quarter notes an octave down)
        step = 2 if g in ("heavy", "shuffle") else 1
        for k in range(0, 8, step):
            t = eighth_t(b0, k)
            n = S(beat * (0.9 if step == 2 else 0.45))
            m = chord - 12 + (7 if (g == "anthem" and k == 6) else 0)
            add(bass, S(t), lp_fast(osc("saw", hz(m), n), 600, 1) * env(n, 0.005, 0.25, 0.4), 0.7)
        # guitar: power chords; palm-muted eighths for drive/punk, held chords for anthem/heavy
        if sparse:
            continue
        if g in ("drive", "punk"):
            for k in range(8):
                n = S(beat * 0.42)
                add(gtr, S(eighth_t(b0, k)), power_chord(chord, n, 4.0) * env(n, 0.004, 0.09, 0.2), 0.45)
        elif g in ("heavy", "shuffle"):
            for k in (0, 3, 5) if g == "heavy" else (0, 3, 4, 6):
                n = S(beat * (1.4 if k == 0 else 0.6))
                add(gtr, S(eighth_t(b0, k)), power_chord(chord - 12, n, 6.0) * env(n, 0.004, 0.5, 0.3), 0.55)
        elif g in ("anthem", "fanfare"):
            n = S(bar * 0.98)
            add(gtr, S(b0), power_chord(chord, n, 3.0) * env(n, 0.01, 1.4, 0.55), 0.38)
        else:   # light: soft triangle pad
            n = S(bar)
            for iv in (0, 3 if 3 in sc else 4, 7):
                add(pad, S(b0), osc("tri", hz(chord + 12 + iv), n) * env(n, 0.3, 2.0, 0.6), 0.12)
        # lead from bar 4 (AABA': the third phrase transposed up a step)
        if long_ and (b // 4) % 2 == 0:
            continue
        if b >= 4 or name == "victory":
            phrase = (b // 2) % 4
            shift = 2 if phrase == 2 else 0
            for k in range(8):
                if rests[k] and name != "victory":
                    continue
                deg = (motif[k] + shift + (1 if (phrase == 3 and k >= 6) else 0)) % len(sc)
                octv = 12 * ((motif[k] + shift) // len(sc))
                m = chord + 12 + sc[deg] + octv
                n = S(beat * (0.48 if g in ("punk", "drive") else 0.9))
                t = np.arange(n) / SR
                vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
                tone = osc(spec["lead"], hz(m) * 1.0, n) * 0.6 + osc("sine", hz(m + 12), n) * 0.25
                tone = lp_fast(tone * vib, 2600, 1)
                add(lead, S(eighth_t(b0, k)), tone * env(n, 0.01, 0.35, 0.5), 0.33)
    mix = 0.9 * drums + 0.8 * bass + 0.75 * gtr + 0.6 * lead + pad
    # fades: a short fade in, a longer tail out
    fin = min(len(mix), int(0.05 * SR))
    mix[:fin] *= np.linspace(0, 1, fin)
    fo = int(1.5 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.tanh(1.2 * mix / (np.abs(mix).max() or 1.0) * 1.6)
    # WRC10: as loud as the WrestleFest pack's music (RMS about 0.13), never past 0.89 peak, so a
    # track sits in the full mix without clipping it
    rms = float(np.sqrt((mix ** 2).mean())) or 1.0
    mix = mix * min(TARGET_RMS / rms, 0.89 / (np.abs(mix).max() or 1.0))
    return (mix * 32767).astype(np.int16)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])                  # names to bake (none: all of them)
    for name, spec in TRACKS.items():
        if only and name not in only:
            continue
        x = build(name, spec)
        path = OUT / f"{name}.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(x.tobytes())
        print(f"{path.name:24s} {len(x) / SR:5.1f} s  {path.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
