"""Pure-Python 44.1 kHz Stereo DSP Engine, Layered Physical Wrestling Foley,
Living Arena Crowd Beds & 16-Bit/32-Bit Clean-Room Arcade Synth-Rock BGM.

Zero external dependencies (stdlib math/random/array/wave only). Every asset is
synthesized once and cached as 44.1 kHz 16-bit stereo WAV under assets/cache_audio/.
"""

from __future__ import annotations

from array import array
import math
import os
import random
import wave

SAMPLE_RATE = 44100
AUDIO_CACHE_VERSION = 1


# =============================================================================
#  CORE PURE-PYTHON DSP PRIMITIVES (BIQUADS, SATURATION, STEREO ARENA REVERB)
# =============================================================================

def _biquad_coeffs(kind: str, fc: float, q: float, rate: int = SAMPLE_RATE) -> tuple[float, float, float, float, float]:
    fc = max(20.0, min(rate * 0.45, fc))
    q = max(0.25, q)
    w0 = 2.0 * math.pi * fc / rate
    cw = math.cos(w0)
    sw = math.sin(w0)
    alpha = sw / (2.0 * q)

    if kind == "lp":
        b0 = (1.0 - cw) * 0.5
        b1 = 1.0 - cw
        b2 = (1.0 - cw) * 0.5
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    elif kind == "hp":
        b0 = (1.0 + cw) * 0.5
        b1 = -(1.0 + cw)
        b2 = (1.0 + cw) * 0.5
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha
    else:  # "bp" (constant skirt gain -> peak gain = Q, normalized by alpha)
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cw
        a2 = 1.0 - alpha

    inv_a0 = 1.0 / a0
    return b0 * inv_a0, b1 * inv_a0, b2 * inv_a0, a1 * inv_a0, a2 * inv_a0


def apply_biquad(buf: list[float], kind: str, fc: float, q: float = 0.707, rate: int = SAMPLE_RATE) -> list[float]:
    b0, b1, b2, a1, a2 = _biquad_coeffs(kind, fc, q, rate)
    x1 = x2 = y1 = y2 = 0.0
    out = [0.0] * len(buf)
    for i, x0 in enumerate(buf):
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y0
        x2 = x1
        x1 = x0
        y2 = y1
        y1 = y0
    return out


def apply_soft_clip(buf: list[float], drive: float = 1.4) -> list[float]:
    """Warm analog/arcade DAC soft saturation for punchy perceived loudness."""
    if drive <= 0.01:
        return buf
    inv_norm = 1.0 / math.tanh(drive)
    tanh = math.tanh
    return [tanh(s * drive) * inv_norm for s in buf]


def normalize_mono(buf: list[float], peak: float = 0.90) -> list[float]:
    m = max((abs(x) for x in buf), default=0.0)
    if m <= 1e-7:
        return buf
    sc = peak / m
    return [x * sc for x in buf]


def normalize_stereo(left: list[float], right: list[float], peak: float = 0.90) -> tuple[list[float], list[float]]:
    m = max(max((abs(x) for x in left), default=0.0), max((abs(x) for x in right), default=0.0))
    if m <= 1e-7:
        return left, right
    sc = peak / m
    return [x * sc for x in left], [x * sc for x in right]


def add_arena_reverb_stereo(
    mono: list[float],
    wet: float = 0.24,
    tail_sec: float = 0.14,
    rate: int = SAMPLE_RATE,
) -> tuple[list[float], list[float]]:
    """Lightweight indoor PPV arena early reflections + dual stereo slapback tail."""
    n_in = len(mono)
    n_out = n_in + int(rate * tail_sec)
    left = [0.0] * n_out
    right = [0.0] * n_out
    for i in range(n_in):
        v = mono[i]
        left[i] = v
        right[i] = v

    if wet <= 0.001:
        return left, right

    # Band-limited arena room reflection signal (removes muddy sub & harsh hiss)
    room_src = apply_biquad(mono, "lp", 3400.0, 0.70, rate)
    room_src = apply_biquad(room_src, "hp", 140.0, 0.70, rate)

    # Asymmetric indoor arena early-reflection taps (ms, gain_L, gain_R)
    taps = (
        (17.0, 0.42, 0.26),
        (29.0, 0.24, 0.40),
        (47.0, 0.30, 0.22),
        (68.0, 0.18, 0.28),
        (96.0, 0.16, 0.14),
        (124.0, 0.10, 0.12),
    )
    for ms, gl, gr in taps:
        d = int(rate * (ms * 0.001))
        glw = gl * wet
        grw = gr * wet
        limit = min(n_in, n_out - d)
        for i in range(limit):
            s = room_src[i]
            j = i + d
            left[j] += s * glw
            right[j] += s * grw
    # Prevent reflected early-echo sums from hard-clipping past 0.95 while preserving quiet foley levels!
    peak = max(max((abs(x) for x in left), default=0.0), max((abs(x) for x in right), default=0.0))
    if peak > 0.95:
        sc = 0.95 / peak
        left = [x * sc for x in left]
        right = [x * sc for x in right]
    return left, right


def upsample_2x_linear(buf: list[float]) -> list[float]:
    """Fast 2x linear upsample (22050 Hz -> 44100 Hz) for crisp retro BGM & long crowd beds."""
    n = len(buf)
    if n < 2:
        return buf + buf
    out = [0.0] * (n * 2)
    for i in range(n - 1):
        a = buf[i]
        b = buf[i + 1]
        j = i * 2
        out[j] = a
        out[j + 1] = 0.5 * (a + b)
    out[-2] = buf[-1]
    out[-1] = buf[-1]
    return out


def make_seamless_loop(buf: list[float], xfade_samples: int) -> list[float]:
    """Equal-power overlap-add tail into head so loop wrap-around is 100% click-free."""
    n = len(buf) - xfade_samples
    if n <= xfade_samples or xfade_samples <= 0:
        return buf
    out = buf[:n]
    half_pi = math.pi * 0.5
    for i in range(xfade_samples):
        u = i / float(xfade_samples)
        g_head = math.sin(u * half_pi)
        g_tail = math.cos(u * half_pi)
        out[i] = buf[i] * g_head + buf[n + i] * g_tail
    return out


def write_stereo_wav(path: str, left: list[float], right: list[float], rate: int = SAMPLE_RATE) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = min(len(left), len(right))
    interleaved = array("h", [0] * (n * 2))
    for i in range(n):
        lv = left[i]
        rv = right[i]
        if lv > 1.0:
            lv = 1.0
        elif lv < -1.0:
            lv = -1.0
        if rv > 1.0:
            rv = 1.0
        elif rv < -1.0:
            rv = -1.0
        j = i * 2
        interleaved[j] = int(lv * 32760.0)
        interleaved[j + 1] = int(rv * 32760.0)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(interleaved.tobytes())


# =============================================================================
#  PHASE 2: LAYERED PHYSICAL WRESTLING FOLEY SYNTHESIZERS (NO VOCAL GRUNTS)
# =============================================================================

def synth_whiff(seed: int = 11, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Swept bandpass martial-arts air cut (replaces unfiltered white-noise sneeze)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.105)
    rng = random.Random(seed)
    noise = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    # Two-band swept perception: high air cut early, lower whoosh mid-tail
    hi = apply_biquad(noise, "bp", 1750.0 * pitch, 2.2, rate)
    lo = apply_biquad(noise, "bp", 620.0 * pitch, 1.8, rate)
    out = [0.0] * n
    sin = math.sin
    pi = math.pi
    for i in range(n):
        t = i / n
        env = (sin(t * pi) ** 1.15) * (1.0 - 0.30 * t)
        out[i] = (hi[i] * (1.0 - t) * 1.1 + lo[i] * (0.4 + 0.9 * t)) * env
    out = normalize_mono(out, 0.56)
    return add_arena_reverb_stereo(out, wet=0.08, tail_sec=0.04)


def synth_dive_whoosh(seed: int = 21, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """High-altitude wind rush for Top-Rope, Apron Springboard, Cage & Ladder Dives!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.36)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    air_hi = apply_biquad(raw, "bp", 1280.0 * pitch, 2.0, rate)
    air_lo = apply_biquad(raw, "bp", 380.0 * pitch, 1.5, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / n
        env = math.sin(t * math.pi) ** 0.72
        hz = (240.0 - 135.0 * t) * pitch
        phase += 2.0 * math.pi * hz / rate
        sub = math.sin(phase) * 0.14 * (1.0 - t)
        out[i] = (air_hi[i] * (1.0 - 0.7 * t) * 0.95 + air_lo[i] * (0.5 + 0.9 * t) + sub) * env
    out = normalize_mono(out, 0.70)
    return add_arena_reverb_stereo(out, wet=0.22, tail_sec=0.10)


def synth_punch(tier: int = 2, seed: int = 101, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Escalating 3-tier Classic Arcade wrestling punch (1=Jab, 2=Cross, 3=Haymaker)."""
    rate = SAMPLE_RATE
    if tier == 1:
        dur, f0, f1, crack_fc, drive, wet = 0.10, 165.0, 62.0, 1650.0, 1.35, 0.12
    elif tier == 3:
        dur, f0, f1, crack_fc, drive, wet = 0.175, 118.0, 38.0, 1950.0, 2.15, 0.28
    else:
        dur, f0, f1, crack_fc, drive, wet = 0.125, 138.0, 48.0, 1420.0, 1.65, 0.18
    n = int(rate * dur)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    crack = apply_biquad(raw, "bp", crack_fc * pitch, 1.5, rate)
    meat = apply_biquad(raw, "lp", 520.0 * pitch, 0.8, rate)

    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / n
        ts = i / rate
        hz = (f1 + (f0 - f1) * math.exp(-ts * 32.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        body = math.sin(phase) * math.exp(-ts * (24.0 if tier < 3 else 17.0)) * (0.95 if tier >= 2 else 0.75)
        slap = crack[i] * math.exp(-ts * 58.0) * (1.8 if tier == 3 else 1.4)
        thud = meat[i] * math.exp(-ts * 28.0) * 0.85
        out[i] = body + slap + thud
    out = apply_soft_clip(out, drive=drive)
    out = normalize_mono(out, 0.82 if tier == 1 else (0.90 if tier == 2 else 0.96))
    return add_arena_reverb_stereo(out, wet=wet, tail_sec=0.09 if tier == 3 else 0.05)


def synth_chop(seed: int = 320, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Iconic razor-sharp open-hand Ric Flair chest slap CRACK + echoing indoor arena slapback!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.14)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    crack_hi = apply_biquad(raw, "bp", 2650.0 * pitch, 1.4, rate)
    crack_air = apply_biquad(raw, "bp", 5200.0 * pitch, 1.8, rate)
    chest_pop = apply_biquad(raw, "bp", 220.0 * pitch, 2.2, rate)

    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (195.0 - 95.0 * min(1.0, ts * 24.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        slap = crack_hi[i] * math.exp(-ts * 75.0) * 2.4 + crack_air[i] * math.exp(-ts * 115.0) * 1.9
        chest = (math.sin(phase) * 0.42 + chest_pop[i] * 0.95) * math.exp(-ts * 38.0)
        out[i] = slap + chest
    out = apply_soft_clip(out, drive=2.0)
    out = normalize_mono(out, 0.95)
    # Pronounced indoor arena echo makes the chop literally ring across the stands!
    return add_arena_reverb_stereo(out, wet=0.44, tail_sec=0.18)


def synth_slap(seed: int = 350, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Crisp high-frequency open-hand face slap snap (shorter, brighter than chest chop)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.11)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    crack = apply_biquad(raw, "bp", 3400.0 * pitch, 1.6, rate)
    snap = apply_biquad(raw, "bp", 6200.0 * pitch, 1.9, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        out[i] = crack[i] * math.exp(-ts * 92.0) * 2.3 + snap[i] * math.exp(-ts * 145.0) * 2.0
    out = apply_soft_clip(out, drive=1.85)
    out = normalize_mono(out, 0.92)
    return add_arena_reverb_stereo(out, wet=0.30, tail_sec=0.12)


def synth_club(seed: int = 370, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Heavy thudding double axe-handle / overhead clubbing strike across neck & traps."""
    rate = SAMPLE_RATE
    n = int(rate * 0.19)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    thump = apply_biquad(raw, "lp", 340.0 * pitch, 0.9, rate)
    smack = apply_biquad(raw, "bp", 1150.0 * pitch, 1.3, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (108.0 - 66.0 * min(1.0, ts * 16.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        body = math.sin(phase) * math.exp(-ts * 15.0) * 1.15
        out[i] = body + thump[i] * math.exp(-ts * 20.0) * 1.3 + smack[i] * math.exp(-ts * 54.0) * 1.4
    out = apply_soft_clip(out, drive=2.1)
    out = normalize_mono(out, 0.96)
    return add_arena_reverb_stereo(out, wet=0.28, tail_sec=0.11)


def synth_body_hit(seed: int = 390, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Hollow solar-plexus / ribcage body-punch thump + wind expulsion."""
    rate = SAMPLE_RATE
    n = int(rate * 0.15)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    hollow = apply_biquad(raw, "bp", 260.0 * pitch, 2.0, rate)
    wind = apply_biquad(raw, "bp", 880.0 * pitch, 1.2, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (132.0 - 78.0 * min(1.0, ts * 20.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(phase) * 0.95 + hollow[i] * 1.35) * math.exp(-ts * 24.0) + wind[i] * math.exp(-ts * 34.0) * 0.65
    out = apply_soft_clip(out, drive=1.7)
    out = normalize_mono(out, 0.90)
    return add_arena_reverb_stereo(out, wet=0.20, tail_sec=0.08)


def synth_kick(seed: int = 112, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Heavy boot-leather Big Boot / Running Clothesline / Dropkick impact!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.21)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    leather = apply_biquad(raw, "bp", 1180.0 * pitch, 1.4, rate)
    low_boom = apply_biquad(raw, "lp", 340.0 * pitch, 0.9, rate)

    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (36.0 + 78.0 * math.exp(-ts * 24.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        sub = math.sin(phase) * math.exp(-ts * 14.5) * 1.15
        snap = leather[i] * math.exp(-ts * 46.0) * 1.65
        body = low_boom[i] * math.exp(-ts * 20.0) * 1.10
        out[i] = sub + snap + body
    out = apply_soft_clip(out, drive=2.1)
    out = normalize_mono(out, 0.95)
    return add_arena_reverb_stereo(out, wet=0.26, tail_sec=0.11)


def synth_superkick(seed: int = 888, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Sweet Chin Music / Scissor Kick: iconic thigh-slap crack + jaw knockout shock + arena echo!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.27)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    whip = apply_biquad(raw, "bp", 2950.0 * pitch, 1.6, rate)
    jaw = apply_biquad(raw, "bp", 1350.0 * pitch, 1.3, rate)

    out = [0.0] * n
    delay_jaw = int(rate * 0.011)  # 11ms after thigh slap -> unmistakable double-crack!
    phase = 0.0
    for i in range(n):
        ts = i / rate
        slap1 = whip[i] * math.exp(-ts * 88.0) * 2.5
        s2 = 0.0
        if i >= delay_jaw:
            tj = (i - delay_jaw) / rate
            hz = (40.0 + 110.0 * math.exp(-tj * 26.0)) * pitch
            phase += 2.0 * math.pi * hz / rate
            s2 = math.sin(phase) * math.exp(-tj * 13.0) * 1.25 + jaw[i] * math.exp(-tj * 42.0) * 1.9
        out[i] = slap1 + s2
    out = apply_soft_clip(out, drive=2.3)
    out = normalize_mono(out, 0.97)
    return add_arena_reverb_stereo(out, wet=0.40, tail_sec=0.18)


def synth_impact_grunt(heavy: bool = False, seed: int = 401, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Short arcade wrestling vocal impact reaction ('ugh/oof') layered beneath physical hit/slam foley."""
    rate = SAMPLE_RATE
    dur = 0.155 if heavy else 0.112
    n = int(rate * dur)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]

    # Glottal pulse train with downward pitch inflection (authentic strained chest grunt)
    f0 = (118.0 if heavy else 136.0) * pitch
    f1 = (68.0 if heavy else 88.0) * pitch
    glottal = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = f1 + (f0 - f1) * math.exp(-ts * (16.0 if heavy else 22.0))
        phase += 2.0 * math.pi * hz / rate
        # Rich harmonic buzz + breathy aspiration
        g = (
            math.sin(phase) * 0.65
            + math.sin(2.0 * phase) * 0.42
            + math.sin(3.0 * phase) * 0.24
            + math.sin(4.0 * phase) * 0.12
            + raw[i] * 0.18
        )
        glottal[i] = g

    # Dual vocal-tract formants ("uh / oof") + throat breath
    f_low = apply_biquad(glottal, "bp", (510.0 if heavy else 560.0) * pitch, 2.6, rate)
    f_mid = apply_biquad(glottal, "bp", (1080.0 if heavy else 1190.0) * pitch, 3.0, rate)
    breath = apply_biquad(raw, "bp", 920.0 * pitch, 1.5, rate)

    out = [0.0] * n
    decay = 16.5 if heavy else 24.0
    for i in range(n):
        ts = i / rate
        atk = min(1.0, ts / 0.007)
        env = atk * math.exp(-ts * decay)
        out[i] = (f_low[i] * 1.45 + f_mid[i] * 0.85 + breath[i] * 0.35) * env
    out = apply_soft_clip(out, drive=1.85 if heavy else 1.50)
    out = normalize_mono(out, 0.86 if heavy else 0.78)
    return add_arena_reverb_stereo(out, wet=0.22 if heavy else 0.15, tail_sec=0.08 if heavy else 0.05)


def synth_guard_block(seed: int = 44, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Dull heavy forearm block thud (distinct from collar-and-elbow lockup)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.105)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    dull = apply_biquad(raw, "lp", 580.0 * pitch, 0.85, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (95.0 + 125.0 * math.exp(-ts * 40.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(phase) * 0.72 + dull[i] * 0.95) * math.exp(-ts * 32.0)
    out = apply_soft_clip(out, drive=1.4)
    out = normalize_mono(out, 0.74)
    return add_arena_reverb_stereo(out, wet=0.10, tail_sec=0.04)


def synth_shoulder_bump(seed: int = 58, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Heavy chest-to-chest running collision thud."""
    rate = SAMPLE_RATE
    n = int(rate * 0.16)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    low = apply_biquad(raw, "lp", 420.0 * pitch, 0.9, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (46.0 + 62.0 * math.exp(-ts * 22.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(phase) * 0.95 + low[i] * 0.85) * math.exp(-ts * 19.0)
    out = apply_soft_clip(out, drive=1.6)
    out = normalize_mono(out, 0.84)
    return add_arena_reverb_stereo(out, wet=0.16, tail_sec=0.07)


def synth_ring_mat(tier: str = "standard", seed: int = 99, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Signature Pro-Wrestling Ring Impact: Sub-bass + Hollow Plywood Deck + Steel Springs + Arena Boom!
    tier in ('light', 'standard', 'heavy', 'finisher', 'bounce')."""
    rate = SAMPLE_RATE
    cfg = {
        "bounce":   (0.15, 96.0,  46.0, 195.0, 0.25, 1.35, 0.16, 0.07, 0.62),
        "light":    (0.22, 92.0,  40.0, 182.0, 0.35, 1.55, 0.22, 0.10, 0.82),
        "standard": (0.34, 82.0,  32.0, 164.0, 0.52, 1.85, 0.30, 0.15, 0.94),
        "heavy":    (0.42, 70.0,  27.0, 148.0, 0.68, 2.20, 0.36, 0.18, 0.97),
        "finisher": (0.52, 62.0,  23.0, 134.0, 0.88, 2.55, 0.42, 0.22, 0.99),
    }[tier]
    dur, f0, f1, wood_fc, spr_amt, drive, wet, tail, peak = cfg
    n = int(rate * dur)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    # Hollow wooden ring deck box modes (150-240 Hz resonance!)
    deck_lo = apply_biquad(raw, "bp", wood_fc * pitch, 2.8, rate)
    deck_hi = apply_biquad(raw, "bp", wood_fc * 1.58 * pitch, 2.2, rate)
    canvas_slap = apply_biquad(raw, "bp", 920.0 * pitch, 1.3, rate)
    spring_noise = apply_biquad(raw, "bp", 680.0 * pitch, 3.6, rate)

    out = [0.0] * n
    phase = 0.0
    ph_wood = 0.0
    decay_sub = 11.0 if tier in ("heavy", "finisher") else (14.5 if tier == "standard" else 20.0)
    for i in range(n):
        ts = i / rate
        hz = (f1 + (f0 - f1) * math.exp(-ts * 20.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        ph_wood += 2.0 * math.pi * (wood_fc * 0.95 * pitch) / rate

        # Layer 1: Seismic sub-bass impact
        sub = math.sin(phase) * math.exp(-ts * decay_sub) * 1.15
        # Layer 2: Hollow plywood deck resonance
        wood = (deck_lo[i] * 1.65 + deck_hi[i] * 0.95 + math.sin(ph_wood) * 0.28) * math.exp(-ts * (decay_sub * 1.25))
        # Layer 3: Sharp canvas surface slap transient
        slap = canvas_slap[i] * math.exp(-ts * 58.0) * 1.25
        # Layer 4: Under-ring steel coil spring creak / rattle (delayed 8ms)
        spr = 0.0
        if ts > 0.008:
            t2 = ts - 0.008
            spr_osc = math.sin(2.0 * math.pi * (465.0 * pitch) * t2) * 0.4 + math.sin(2.0 * math.pi * (790.0 * pitch) * t2) * 0.25
            spr = (spring_noise[i] * 0.75 + spr_osc * 0.22) * math.exp(-t2 * 22.0) * spr_amt
        # Optional twin-plank sub-crack on finishers!
        extra = 0.0
        if tier == "finisher" and 0.018 <= ts <= 0.12:
            t3 = ts - 0.018
            extra = canvas_slap[i] * math.exp(-t3 * 42.0) * 1.1
        out[i] = sub + wood + slap + spr + extra

    out = apply_soft_clip(out, drive=drive)
    out = normalize_mono(out, peak)
    return add_arena_reverb_stereo(out, wet=wet, tail_sec=tail)


def synth_stomp(on_mat: bool = False, seed: int = 92, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Boot stomp: on_mat=True gives hollow ring-deck Tuning-Up-The-Band stomp; False gives meaty gut stomp."""
    rate = SAMPLE_RATE
    dur = 0.19 if on_mat else 0.145
    n = int(rate * dur)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    heel = apply_biquad(raw, "bp", (980.0 if on_mat else 740.0) * pitch, 1.8, rate)
    deck = apply_biquad(raw, "bp", (172.0 if on_mat else 135.0) * pitch, 2.5, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = ((38.0 + 52.0 * math.exp(-ts * 26.0)) if on_mat else (44.0 + 68.0 * math.exp(-ts * 32.0))) * pitch
        phase += 2.0 * math.pi * hz / rate
        sub = math.sin(phase) * math.exp(-ts * (16.0 if on_mat else 22.0))
        wood = deck[i] * math.exp(-ts * (18.0 if on_mat else 28.0)) * (1.7 if on_mat else 0.9)
        crack = heel[i] * math.exp(-ts * 64.0) * (1.55 if on_mat else 1.25)
        out[i] = sub + wood + crack
    out = apply_soft_clip(out, drive=1.75)
    out = normalize_mono(out, 0.88 if on_mat else 0.84)
    return add_arena_reverb_stereo(out, wet=0.28 if on_mat else 0.16, tail_sec=0.10 if on_mat else 0.06)


def synth_step_run(seed: int = 19, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Subtle muffled hollow-canvas running boot step during rope runs."""
    rate = SAMPLE_RATE
    n = int(rate * 0.072)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    board = apply_biquad(raw, "bp", 190.0 * pitch, 2.0, rate)
    scuff = apply_biquad(raw, "bp", 780.0 * pitch, 1.5, rate)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        ts = i / rate
        hz = (95.0 - 40.0 * min(1.0, ts * 20.0)) * pitch
        phase += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(phase) * 0.45 + board[i] * 1.15 + scuff[i] * 0.55) * math.exp(-ts * 46.0)
    out = normalize_mono(out, 0.34)
    return add_arena_reverb_stereo(out, wet=0.10, tail_sec=0.03)


def synth_rope(seed: int = 33, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Authentic taut tape-wrapped steel ring cable twang + turnbuckle tension creak!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.24)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    creak = apply_biquad(raw, "bp", 1580.0 * pitch, 4.5, rate)
    brace = apply_biquad(raw, "lp", 320.0 * pitch, 0.9, rate)

    out = [0.0] * n
    p1 = p2 = 0.0
    for i in range(n):
        ts = i / rate
        # Slight upward pitch bend as cable stretches taut then settles!
        stretch = 1.0 + 0.14 * math.exp(-ts * 18.0) - 0.10 * math.exp(-ts * 6.0)
        f1 = 86.0 * pitch * stretch
        f2 = 178.0 * pitch * stretch
        p1 += 2.0 * math.pi * f1 / rate
        p2 += 2.0 * math.pi * f2 / rate
        cable = (math.sin(p1) * 0.65 + math.sin(p2) * 0.30 + math.sin(p1 * 3.02) * 0.14) * math.exp(-ts * 13.0)
        turnbuckle = (creak[i] * 0.85 + math.sin(2.0 * math.pi * 1120.0 * pitch * ts) * 0.14) * math.exp(-ts * 26.0)
        thump = brace[i] * math.exp(-ts * 34.0) * 0.75
        out[i] = cable + turnbuckle + thump
    out = apply_soft_clip(out, drive=1.45)
    out = normalize_mono(out, 0.76)
    return add_arena_reverb_stereo(out, wet=0.18, tail_sec=0.08)


# WRC10.2: layers under a landing, by weight ---------------------------------------------------------
BODY_THUD = {           # weight -> (seconds, start Hz, end Hz, flesh band Hz, level)
    "light": (0.20, 150.0, 92.0, 420.0, 0.62),
    "heavy": (0.27, 118.0, 66.0, 330.0, 0.74),
    "super": (0.36, 92.0, 48.0, 250.0, 0.84),
}


def synth_body_thud(weight: str = "heavy", seed: int = 501, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """A body meeting the canvas: a falling low thump and a short flesh smack; bigger men go
    lower and longer."""
    rate = SAMPLE_RATE
    dur, f0, f1, band, level = BODY_THUD[weight]
    n = int(rate * dur)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    flesh = apply_biquad(raw, "bp", band * pitch, 1.6, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (f1 + (f0 - f1) * math.exp(-ts * 16.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        thump = math.sin(ph) * math.exp(-ts * (5.5 / dur)) * 1.1
        smack = flesh[i] * math.exp(-ts * 70.0) * 1.4
        out[i] = thump + smack
    out = apply_soft_clip(out, drive=1.6)
    out = normalize_mono(out, level)
    return add_arena_reverb_stereo(out, wet=0.16, tail_sec=0.10)


def synth_ring_rattle(seed: int = 531, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """The whole ring shaking after a big landing: turnbuckle chains jingling, the ropes
    humming and the posts ringing, over about half a second."""
    rate = SAMPLE_RATE
    n = int(rate * 0.55)
    rng = random.Random(seed)
    out = [0.0] * n
    partials = [(2350.0, 0.30), (3170.0, 0.24), (4420.0, 0.18), (5630.0, 0.12)]
    # chain links: a burst of short metallic ticks, thinning out
    t = 0.0
    while t < 0.42:
        amp = math.exp(-t * 6.0) * (0.5 + 0.5 * rng.random())
        start = int(t * rate)
        for f, g in partials:
            ff = f * pitch * (0.97 + 0.06 * rng.random())
            for k in range(int(rate * 0.012)):
                if start + k >= n:
                    break
                out[start + k] += math.sin(2.0 * math.pi * ff * k / rate) * g * amp * math.exp(-k / (rate * 0.003))
        t += 0.012 + 0.03 * rng.random() * (1.0 + t * 4.0)
    p1 = p2 = 0.0
    for i in range(n):
        ts = i / rate
        p1 += 2.0 * math.pi * 88.0 * pitch / rate
        p2 += 2.0 * math.pi * 176.0 * pitch / rate
        out[i] += (math.sin(p1) * 0.40 + math.sin(p2) * 0.18) * math.exp(-ts * 7.0) * min(1.0, ts * 60.0)
        out[i] += math.sin(2.0 * math.pi * 612.0 * pitch * ts) * 0.08 * math.exp(-ts * 9.0)
    out = apply_soft_clip(out, drive=1.3)
    out = normalize_mono(out, 0.66)
    return add_arena_reverb_stereo(out, wet=0.22, tail_sec=0.12)


def synth_corner_crash(seed: int = 66, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Irish Whip into padded Turnbuckle: dense foam thud + steel ring-post shudder + cable hum!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.34)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    pad_thud = apply_biquad(raw, "lp", 420.0 * pitch, 0.8, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (42.0 + 68.0 * math.exp(-ts * 24.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        pad = (math.sin(ph) * 0.95 + pad_thud[i] * 0.90) * math.exp(-ts * 15.0)
        post = (
            math.sin(2.0 * math.pi * 238.0 * pitch * ts) * 0.32
            + math.sin(2.0 * math.pi * 512.0 * pitch * ts) * 0.22
            + math.sin(2.0 * math.pi * 92.0 * pitch * ts) * 0.28
        ) * math.exp(-ts * 11.5)
        out[i] = pad + post
    out = apply_soft_clip(out, drive=1.8)
    out = normalize_mono(out, 0.90)
    return add_arena_reverb_stereo(out, wet=0.28, tail_sec=0.14)


def synth_lockup(seed: int = 7, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Meaty Collar-and-Elbow shoulder/chest clash + crisp hand-slap onto traps."""
    rate = SAMPLE_RATE
    n = int(rate * 0.125)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    slap = apply_biquad(raw, "bp", 1250.0 * pitch, 1.5, rate)
    chest = apply_biquad(raw, "lp", 360.0 * pitch, 0.9, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (74.0 + 96.0 * math.exp(-ts * 34.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(ph) * 0.78 + chest[i] * 0.85) * math.exp(-ts * 24.0) + slap[i] * math.exp(-ts * 62.0) * 1.15
    out = apply_soft_clip(out, drive=1.55)
    out = normalize_mono(out, 0.78)
    return add_arena_reverb_stereo(out, wet=0.14, tail_sec=0.05)


def synth_grab(seed: int = 13, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Subtle wrist/cloth grab for grapple approach, hair pull-up & pin cover start."""
    rate = SAMPLE_RATE
    n = int(rate * 0.075)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    cloth = apply_biquad(raw, "bp", 860.0 * pitch, 1.4, rate)
    out = [cloth[i] * math.sin((i / n) * math.pi) * (1.0 - 0.35 * (i / n)) for i in range(n)]
    out = normalize_mono(out, 0.46)
    return add_arena_reverb_stereo(out, wet=0.06, tail_sec=0.03)


def synth_lift(seed: int = 211, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Pure physical hoisting whoosh + deep canvas boot-plant creak (no synthetic voice grunt!)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.18)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    whoosh_lo = apply_biquad(raw, "bp", 340.0 * pitch, 1.6, rate)
    whoosh_hi = apply_biquad(raw, "bp", 920.0 * pitch, 1.8, rate)
    out = [0.0] * n
    for i in range(n):
        t = i / n
        env = math.sin(t * math.pi) ** 0.85
        # Rising air displacement as opponent is hoisted overhead!
        out[i] = (whoosh_lo[i] * (1.0 - 0.5 * t) + whoosh_hi[i] * (0.3 + 1.1 * t)) * env
    out = normalize_mono(out, 0.56)
    return add_arena_reverb_stereo(out, wet=0.12, tail_sec=0.05)


def synth_mash_tug(step: int = 0) -> tuple[list[float], list[float]]:
    """Tactile physical grapple tug-of-war beat (escalates cleanly across tiers 0..3)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.052)
    rng = random.Random(700 + step * 17)
    pitch = 1.0 + step * 0.14
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    tick = apply_biquad(raw, "bp", 1350.0 * pitch, 2.2, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (210.0 * pitch) * (1.0 - 0.35 * (i / n))
        ph += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(ph) * 0.52 + tick[i] * 0.85) * math.exp(-ts * 58.0)
    out = normalize_mono(out, 0.42 + step * 0.04)
    return add_arena_reverb_stereo(out, wet=0.06, tail_sec=0.02)


def synth_tier_up() -> tuple[list[float], list[float]]:
    """Crisp arcade ratchet click when grapple lead crosses a Live Tier Threshold (0.38/0.60/0.80)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.085)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        f = 780.0 if ts < 0.032 else 1175.0
        env = math.exp(-(ts if ts < 0.032 else ts - 0.032) * 48.0)
        out[i] = (math.sin(2.0 * math.pi * f * ts) * 0.65 + math.sin(2.0 * math.pi * f * 2.0 * ts) * 0.25) * env
    out = normalize_mono(out, 0.50)
    return add_arena_reverb_stereo(out, wet=0.10, tail_sec=0.03)


def synth_table_break(seed: int = 777, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Blockbuster Announce Table Crash: Sub boom + 6 staggered splintering wood cracks + metal legs!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.54)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    wood_hi = apply_biquad(raw, "bp", 2250.0 * pitch, 1.5, rate)
    wood_mid = apply_biquad(raw, "bp", 960.0 * pitch, 1.4, rate)

    # 6 staggered sharp plywood splinter bursts across first 220ms
    cracks = (
        (0.000, 1.50, 58.0),
        (0.024, 1.35, 64.0),
        (0.056, 1.20, 52.0),
        (0.095, 1.05, 58.0),
        (0.145, 0.85, 48.0),
        (0.205, 0.65, 42.0),
    )
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (28.0 + 54.0 * math.exp(-ts * 18.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        boom = math.sin(ph) * math.exp(-ts * 9.5) * 1.15
        splinter = 0.0
        for c_t, c_amp, c_dec in cracks:
            if ts >= c_t:
                dt_c = ts - c_t
                if dt_c < 0.09:
                    splinter += (wood_hi[i] * 1.15 + wood_mid[i] * 0.85) * math.exp(-dt_c * c_dec) * c_amp
        # Folding steel table legs clattering at 40ms
        legs = 0.0
        if ts >= 0.04:
            tl = ts - 0.04
            legs = (
                math.sin(2.0 * math.pi * 410.0 * pitch * tl) * 0.25
                + math.sin(2.0 * math.pi * 835.0 * pitch * tl) * 0.20
                + math.sin(2.0 * math.pi * 1390.0 * pitch * tl) * 0.14
            ) * math.exp(-tl * 11.0)
        out[i] = boom + splinter + legs
    out = apply_soft_clip(out, drive=2.2)
    out = normalize_mono(out, 0.98)
    return add_arena_reverb_stereo(out, wet=0.36, tail_sec=0.20)


def synth_chair_pickup() -> tuple[list[float], list[float]]:
    """Metallic folding steel chair grab/unfold clack."""
    rate = SAMPLE_RATE
    n = int(rate * 0.16)
    rng = random.Random(515)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    scrape = apply_biquad(raw, "bp", 2400.0, 2.5, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        e1 = math.exp(-ts * 38.0)
        e2 = math.exp(-max(0.0, ts - 0.045) * 32.0) if ts >= 0.045 else 0.0
        metal = (
            math.sin(2.0 * math.pi * 780.0 * ts) * 0.35
            + math.sin(2.0 * math.pi * 1490.0 * ts) * 0.28
            + scrape[i] * 0.85
        )
        out[i] = metal * (e1 * 0.7 + e2 * 0.9)
    out = normalize_mono(out, 0.66)
    return add_arena_reverb_stereo(out, wet=0.16, tail_sec=0.06)


def synth_chair_shot(seed: int = 555, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Wicked Attitude-Era Steel Chair CRACK-CLANG with resonant steel-sheet ring & arena echo!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.42)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    crack = apply_biquad(raw, "bp", 2850.0 * pitch, 1.4, rate)
    out = [0.0] * n
    ph_b = 0.0
    for i in range(n):
        ts = i / rate
        hz_b = (68.0 + 82.0 * math.exp(-ts * 30.0)) * pitch
        ph_b += 2.0 * math.pi * hz_b / rate
        bend = 1.0 + 0.04 * math.exp(-ts * 35.0)
        # Inharmonic folding steel seat sheet partials
        steel = (
            math.sin(2.0 * math.pi * 565.0 * pitch * bend * ts) * 0.44
            + math.sin(2.0 * math.pi * 1055.0 * pitch * bend * ts) * 0.36
            + math.sin(2.0 * math.pi * 1675.0 * pitch * ts) * 0.25
            + math.sin(2.0 * math.pi * 2460.0 * pitch * ts) * 0.16
        ) * math.exp(-ts * 9.5)
        impact = crack[i] * math.exp(-ts * 62.0) * 2.4 + math.sin(ph_b) * math.exp(-ts * 18.0) * 0.65
        out[i] = steel + impact
    out = apply_soft_clip(out, drive=2.2)
    out = normalize_mono(out, 0.96)
    return add_arena_reverb_stereo(out, wet=0.40, tail_sec=0.20)


def synth_cage_clang(seed: int = 808, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Classic 18-Ft Blue Steel Cage bar CLANG + rattling chain-link shudder + deep boom."""
    rate = SAMPLE_RATE
    n = int(rate * 0.50)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    rattle = apply_biquad(raw, "bp", 1850.0 * pitch, 2.0, rate)
    out = [0.0] * n
    ph_b = 0.0
    for i in range(n):
        ts = i / rate
        hz_b = (48.0 + 44.0 * math.exp(-ts * 18.0)) * pitch
        ph_b += 2.0 * math.pi * hz_b / rate
        bars = (
            math.sin(2.0 * math.pi * 278.0 * pitch * ts) * 0.40
            + math.sin(2.0 * math.pi * 518.0 * pitch * ts) * 0.34
            + math.sin(2.0 * math.pi * 842.0 * pitch * ts) * 0.24
            + math.sin(2.0 * math.pi * 1315.0 * pitch * ts) * 0.16
        ) * math.exp(-ts * 7.2)
        shudder = rattle[i] * (0.75 + 0.25 * math.sin(ts * 95.0)) * math.exp(-ts * 15.0) * 1.1
        boom = math.sin(ph_b) * math.exp(-ts * 13.0) * 0.58
        out[i] = bars + shudder + boom
    out = apply_soft_clip(out, drive=1.9)
    out = normalize_mono(out, 0.94)
    return add_arena_reverb_stereo(out, wet=0.36, tail_sec=0.20)


def synth_cage_climb(seed: int = 812, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Quick hollow steel bar grip clank when scaling the Blue Steel Cage."""
    rate = SAMPLE_RATE
    n = int(rate * 0.095)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    clink = apply_biquad(raw, "bp", 1600.0 * pitch, 2.8, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        bars = (math.sin(2.0 * math.pi * 395.0 * pitch * ts) * 0.40 + math.sin(2.0 * math.pi * 760.0 * pitch * ts) * 0.28)
        out[i] = (bars + clink[i] * 0.9) * math.exp(-ts * 38.0)
    out = normalize_mono(out, 0.56)
    return add_arena_reverb_stereo(out, wet=0.16, tail_sec=0.05)


def synth_ladder_pickup() -> tuple[list[float], list[float]]:
    """Hollow aluminum stepladder pickup rattle."""
    rate = SAMPLE_RATE
    n = int(rate * 0.18)
    rng = random.Random(610)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    hi = apply_biquad(raw, "bp", 2300.0, 2.4, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        e = math.exp(-ts * 24.0) + (0.75 * math.exp(-(ts - 0.055) * 28.0) if ts >= 0.055 else 0.0)
        alum = (
            math.sin(2.0 * math.pi * 645.0 * ts) * 0.34
            + math.sin(2.0 * math.pi * 1210.0 * ts) * 0.26
            + math.sin(2.0 * math.pi * 1980.0 * ts) * 0.18
            + hi[i] * 0.65
        )
        out[i] = alum * e
    out = normalize_mono(out, 0.70)
    return add_arena_reverb_stereo(out, wet=0.18, tail_sec=0.07)


def synth_ladder_setup() -> tuple[list[float], list[float]]:
    """A-frame aluminum hinge lock CLACK + feet planting firmly onto the ring canvas."""
    rate = SAMPLE_RATE
    n = int(rate * 0.24)
    rng = random.Random(611)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    clack = apply_biquad(raw, "bp", 2650.0, 2.2, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        # Hinge snap at t=0, canvas foot plant at t=0.065s
        s1 = (math.sin(2.0 * math.pi * 720.0 * ts) * 0.35 + math.sin(2.0 * math.pi * 1490.0 * ts) * 0.30 + clack[i] * 0.9) * math.exp(-ts * 42.0)
        s2 = 0.0
        if ts >= 0.065:
            t2 = ts - 0.065
            ph += 2.0 * math.pi * (88.0 - 30.0 * min(1.0, t2 * 10.0)) / rate
            s2 = (math.sin(ph) * 0.72 + math.sin(2.0 * math.pi * 590.0 * t2) * 0.28) * math.exp(-t2 * 22.0)
        out[i] = s1 + s2
    out = apply_soft_clip(out, drive=1.5)
    out = normalize_mono(out, 0.80)
    return add_arena_reverb_stereo(out, wet=0.22, tail_sec=0.09)


def synth_ladder_climb(seed: int = 620, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Bright hollow aluminum rung boot clink."""
    rate = SAMPLE_RATE
    n = int(rate * 0.09)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    tap = apply_biquad(raw, "bp", 2100.0 * pitch, 2.8, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        rung = (
            math.sin(2.0 * math.pi * 680.0 * pitch * ts) * 0.38
            + math.sin(2.0 * math.pi * 1290.0 * pitch * ts) * 0.28
            + math.sin(2.0 * math.pi * 2120.0 * pitch * ts) * 0.16
            + tap[i] * 0.75
        )
        out[i] = rung * math.exp(-ts * 44.0)
    out = normalize_mono(out, 0.56)
    return add_arena_reverb_stereo(out, wet=0.14, tail_sec=0.04)


def synth_ladder_bash(seed: int = 630, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Bright, loud hollow aluminum stepladder bash impact!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.40)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    crack = apply_biquad(raw, "bp", 2550.0 * pitch, 1.5, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        ph += 2.0 * math.pi * ((54.0 + 62.0 * math.exp(-ts * 24.0)) * pitch) / rate
        alum = (
            math.sin(2.0 * math.pi * 490.0 * pitch * ts) * 0.38
            + math.sin(2.0 * math.pi * 925.0 * pitch * ts) * 0.36
            + math.sin(2.0 * math.pi * 1545.0 * pitch * ts) * 0.26
            + math.sin(2.0 * math.pi * 2440.0 * pitch * ts) * 0.18
        ) * math.exp(-ts * 10.5)
        out[i] = alum + math.sin(ph) * math.exp(-ts * 16.0) * 0.85 + crack[i] * math.exp(-ts * 54.0) * 2.1
    out = apply_soft_clip(out, drive=2.1)
    out = normalize_mono(out, 0.95)
    return add_arena_reverb_stereo(out, wet=0.36, tail_sec=0.18)


def synth_ladder_crash(seed: int = 640, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Multi-bounce aluminum stepladder clatter & crash onto the ring canvas!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.56)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    clatter = apply_biquad(raw, "bp", 2200.0 * pitch, 1.8, rate)
    bounces = ((0.000, 1.00, 14.0), (0.145, 0.68, 18.0), (0.275, 0.42, 22.0), (0.370, 0.24, 26.0))
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = 0.0
        for bt, ba, bdec in bounces:
            if ts >= bt:
                tb = ts - bt
                if tb < 0.26:
                    alum = (
                        math.sin(2.0 * math.pi * 535.0 * pitch * tb) * 0.34
                        + math.sin(2.0 * math.pi * 990.0 * pitch * tb) * 0.30
                        + math.sin(2.0 * math.pi * 1680.0 * pitch * tb) * 0.22
                        + math.sin(2.0 * math.pi * (86.0 - 32.0 * min(1.0, tb * 10.0)) * tb) * 0.46
                        + clatter[i] * 0.85 * math.exp(-tb * 42.0)
                    )
                    s += alum * math.exp(-tb * bdec) * ba
        out[i] = s
    out = apply_soft_clip(out, drive=1.9)
    out = normalize_mono(out, 0.93)
    return add_arena_reverb_stereo(out, wet=0.34, tail_sec=0.18)


def synth_belt_chain(seed: int = 650, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Metallic championship belt carabiner & chain-link jingle during unhook!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.14)
    rng = random.Random(seed)
    clinks = ((0.0, 1.0), (0.032, 0.72), (0.068, 0.55))
    freqs = (2680.0, 3890.0, 5240.0, 6910.0)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        v = 0.0
        for ct, ca in clinks:
            if ts >= ct:
                tc = ts - ct
                e = math.exp(-tc * 68.0) * ca
                if e > 0.002:
                    s = 0.0
                    for idx_f, f0 in enumerate(freqs):
                        s += math.sin(2.0 * math.pi * f0 * pitch * (1.0 + 0.03 * idx_f) * tc) * (0.40 - 0.07 * idx_f)
                    v += (s + (rng.random() * 2.0 - 1.0) * 0.14) * e
        out[i] = v
    out = normalize_mono(out, 0.62)
    return add_arena_reverb_stereo(out, wet=0.20, tail_sec=0.06)


def synth_ref_slap(count_num: int = 1) -> tuple[list[float], list[float]]:
    """Iconic Referee open-palm pinfall mat slap — escalating sharpness & tension across 1… 2… 3!"""
    rate = SAMPLE_RATE
    pitch = 0.96 + (count_num - 1) * 0.065
    n = int(rate * 0.22)
    rng = random.Random(900 + count_num * 31)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    palm = apply_biquad(raw, "bp", 1850.0 * pitch, 1.5, rate)
    deck = apply_biquad(raw, "bp", 178.0 * pitch, 2.4, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (44.0 + 68.0 * math.exp(-ts * 26.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        slap = palm[i] * math.exp(-ts * 68.0) * (1.9 + 0.25 * count_num)
        wood = (deck[i] * 1.45 + math.sin(ph) * 0.85) * math.exp(-ts * 18.0)
        out[i] = slap + wood
    out = apply_soft_clip(out, drive=1.7 + 0.15 * count_num)
    out = normalize_mono(out, 0.86 + 0.045 * count_num)
    return add_arena_reverb_stereo(out, wet=0.34, tail_sec=0.14)


def synth_ringout_tick(urgent: bool = False) -> tuple[list[float], list[float]]:
    """Clean understated timekeeper count pulse for Ring-Out 1..9."""
    rate = SAMPLE_RATE
    n = int(rate * 0.09)
    f = 660.0 if urgent else 520.0
    out = [
        (math.sin(2.0 * math.pi * f * (i / rate)) * 0.65 + math.sin(2.0 * math.pi * f * 1.5 * (i / rate)) * 0.25)
        * math.exp(-(i / rate) * 34.0)
        for i in range(n)
    ]
    out = normalize_mono(out, 0.44 if urgent else 0.32)
    return add_arena_reverb_stereo(out, wet=0.16, tail_sec=0.05)


def synth_ref_whistle() -> tuple[list[float], list[float]]:
    """Sharp pea-whistle warning trill for illegal chokehold / steel chair DQ warnings!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.24)
    rng = random.Random(911)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    breath = apply_biquad(raw, "bp", 2900.0, 4.0, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        p = i / n
        env = min(1.0, p * 18.0) * min(1.0, (1.0 - p) * 10.0)
        pea = 1.0 + 0.045 * math.sin(2.0 * math.pi * 38.0 * ts)
        amp_mod = 0.78 + 0.22 * math.sin(2.0 * math.pi * 38.0 * ts)
        ph += 2.0 * math.pi * (2760.0 * pea) / rate
        out[i] = (math.sin(ph) * 0.72 + math.sin(ph * 2.0) * 0.14 + breath[i] * 0.35) * amp_mod * env
    out = normalize_mono(out, 0.76)
    return add_arena_reverb_stereo(out, wet=0.28, tail_sec=0.11)


def synth_ref_bump() -> tuple[list[float], list[float]]:
    """Referee Knocked Down: mat thud + cut-off mini whistle chirp so you instantly hear the Ref is down!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.28)
    rng = random.Random(912)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    deck = apply_biquad(raw, "bp", 185.0, 2.2, rate)
    out = [0.0] * n
    ph_b = ph_w = 0.0
    for i in range(n):
        ts = i / rate
        ph_b += 2.0 * math.pi * (42.0 + 58.0 * math.exp(-ts * 22.0)) / rate
        thud = (math.sin(ph_b) * 0.95 + deck[i] * 1.35) * math.exp(-ts * 15.0)
        chirp = 0.0
        if ts < 0.085:
            fw = 2650.0 - 650.0 * (ts / 0.085)
            ph_w += 2.0 * math.pi * fw / rate
            chirp = math.sin(ph_w) * math.sin((ts / 0.085) * math.pi) * 0.38
        out[i] = thud + chirp
    out = apply_soft_clip(out, drive=1.7)
    out = normalize_mono(out, 0.90)
    return add_arena_reverb_stereo(out, wet=0.28, tail_sec=0.12)


def synth_brass_bell(pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Authentic Inharmonic Pro-Wrestling Brass Timekeeper's Bell (NOT a harmonic doorbell!)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.92)
    rng = random.Random(1993)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    hammer = apply_biquad(raw, "bp", 3800.0 * pitch, 2.0, rate)

    f0 = 784.0 * pitch
    # Authentic metallic bell inharmonic modes: (ratio, amp, decay)
    modes = (
        (1.000, 0.48, 3.1),
        (1.006, 0.22, 3.3),   # Natural brass asymmetry beat shimmer!
        (2.000, 0.34, 4.4),
        (2.756, 0.28, 6.2),
        (4.070, 0.18, 9.5),
        (5.404, 0.12, 14.0),
    )
    out = [0.0] * n
    two_pi = 2.0 * math.pi
    sin = math.sin
    exp = math.exp
    for i in range(n):
        ts = i / rate
        s = hammer[i] * exp(-ts * 120.0) * 1.4
        for ratio, amp, dec in modes:
            s += sin(two_pi * (f0 * ratio) * ts) * amp * exp(-ts * dec)
        out[i] = s
    out = apply_soft_clip(out, drive=1.25)
    out = normalize_mono(out, 0.88)
    return add_arena_reverb_stereo(out, wet=0.34, tail_sec=0.22)


def synth_rumble_buzzer() -> tuple[list[float], list[float]]:
    """Madison Square Garden Royal Rumble Entrant Horn Buzzer (band-limited brass + arena echo!)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.80)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        p = i / n
        env = min(1.0, p * 22.0) * min(1.0, (1.0 - p) * 9.0)
        # Rich band-limited additive horn cluster (detuned brass buzzer, zero harsh aliasing!)
        s = 0.0
        for base_f, weight in ((146.83, 0.50), (155.56, 0.45), (220.0, 0.22)):
            for h in range(1, 9):
                s += math.sin(2.0 * math.pi * (base_f * h) * ts) * (weight / (h ** 0.85))
        out[i] = s * env
    out = apply_biquad(out, "lp", 2600.0, 0.85, rate)
    out = apply_soft_clip(out, drive=1.8)
    out = normalize_mono(out, 0.90)
    return add_arena_reverb_stereo(out, wet=0.38, tail_sec=0.22)


def synth_rumble_tick(final_three: bool = False) -> tuple[list[float], list[float]]:
    """Stadium countdown beep (10..4 crisp clock beep; 3..2..1 urgent dual-harmonic chime!)."""
    rate = SAMPLE_RATE
    n = int(rate * (0.12 if final_three else 0.085))
    f = 987.77 if final_three else 740.0
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        env = math.exp(-ts * (18.0 if final_three else 26.0))
        s = math.sin(2.0 * math.pi * f * ts) * 0.65 + math.sin(2.0 * math.pi * f * 1.5 * ts) * (0.35 if final_three else 0.15)
        out[i] = s * env
    out = normalize_mono(out, 0.72 if final_three else 0.56)
    return add_arena_reverb_stereo(out, wet=0.24, tail_sec=0.08)


def synth_parry(seed: int = 216, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Crisp forearm clash + Capcom CPS-2 heroic flash chime for Perfect Parry / Reversal / 2.9 Spirit!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.21)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    clash = apply_biquad(raw, "bp", 2100.0 * pitch, 1.8, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        chime = (
            math.sin(2.0 * math.pi * 1046.5 * pitch * ts) * 0.45 * math.exp(-ts * 16.0)
            + math.sin(2.0 * math.pi * 1568.0 * pitch * ts) * 0.36 * math.exp(-ts * 19.0)
            + math.sin(2.0 * math.pi * 2093.0 * pitch * ts) * 0.24 * math.exp(-ts * 24.0)
        )
        out[i] = chime + clash[i] * math.exp(-ts * 68.0) * 1.15
    out = normalize_mono(out, 0.84)
    return add_arena_reverb_stereo(out, wet=0.26, tail_sec=0.10)


def synth_kickout(seed: int = 236, pitch: float = 1.0) -> tuple[list[float], list[float]]:
    """Explosive shoulder-thrust mat escape burst for Pin Kick-Outs!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.18)
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    burst = apply_biquad(raw, "bp", 920.0 * pitch, 1.3, rate)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        hz = (72.0 + 135.0 * min(1.0, ts * 9.0)) * pitch
        ph += 2.0 * math.pi * hz / rate
        out[i] = (math.sin(ph) * 0.72 + burst[i] * 1.25) * math.exp(-ts * 22.0)
    out = apply_soft_clip(out, drive=1.6)
    out = normalize_mono(out, 0.84)
    return add_arena_reverb_stereo(out, wet=0.22, tail_sec=0.08)


def synth_finisher_sting() -> tuple[list[float], list[float]]:
    """32-Bit Arcade Signature Finisher Sting: Sub-bass drop + power-chord brass/guitar stab!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.40)
    out = [0.0] * n
    ph_sub = 0.0
    # Power chord D3 + A3 + D4 + F#4/A4 rock stab!
    chord = (146.83, 220.0, 293.66, 440.0, 587.33)
    for i in range(n):
        ts = i / rate
        ph_sub += 2.0 * math.pi * (42.0 + 98.0 * math.exp(-ts * 16.0)) / rate
        sub = math.sin(ph_sub) * math.exp(-ts * 7.5) * 0.85
        stab = 0.0
        for idx_c, fc in enumerate(chord):
            # Sawtooth-like 3-harmonic arcade FM stab
            w = 0.28 / (1.0 + 0.22 * idx_c)
            stab += (math.sin(2.0 * math.pi * fc * ts) + 0.45 * math.sin(4.0 * math.pi * fc * ts) + 0.22 * math.sin(6.0 * math.pi * fc * ts)) * w
        env_s = min(1.0, ts * 90.0) * math.exp(-ts * 7.0)
        out[i] = sub + stab * env_s
    out = apply_soft_clip(out, drive=2.1)
    out = normalize_mono(out, 0.92)
    return add_arena_reverb_stereo(out, wet=0.34, tail_sec=0.18)


def synth_finisher_ready() -> tuple[list[float], list[float]]:
    """Crisp ascending 3-note electric surge when Momentum reaches 100% (FINISHER READY!)."""
    rate = SAMPLE_RATE
    n = int(rate * 0.30)
    notes = (587.33, 739.99, 880.0, 1174.66)
    step_s = 0.055
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = 0.0
        for idx_n, fn in enumerate(notes):
            t0 = idx_n * step_s
            if ts >= t0:
                tn = ts - t0
                s += (math.sin(2.0 * math.pi * fn * tn) * 0.6 + math.sin(4.0 * math.pi * fn * tn) * 0.25) * math.exp(-tn * 18.0)
        out[i] = s
    out = normalize_mono(out, 0.68)
    return add_arena_reverb_stereo(out, wet=0.24, tail_sec=0.10)


def synth_dizzy() -> tuple[list[float], list[float]]:
    """Classic retro arcade spinning-stars daze shimmer when a wrestler gets DAZED!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.28)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        ts = i / rate
        p = i / n
        hz = (920.0 - 340.0 * p) + 85.0 * math.sin(2.0 * math.pi * 22.0 * ts)
        ph += 2.0 * math.pi * hz / rate
        env = math.sin(p * math.pi) ** 0.75
        out[i] = (math.sin(ph) * 0.7 + math.sin(ph * 2.0) * 0.2) * env
    out = normalize_mono(out, 0.56)
    return add_arena_reverb_stereo(out, wet=0.20, tail_sec=0.08)


def synth_tag_slap(hot: bool = False) -> tuple[list[float], list[float]]:
    """Tag Team crisp palm-slap (hot=True adds explosive arcade Hot Tag energy surge!)."""
    rate = SAMPLE_RATE
    n = int(rate * (0.34 if hot else 0.14))
    rng = random.Random(1575 if hot else 1581)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    clap = apply_biquad(raw, "bp", 2150.0, 1.4, rate)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        slap = clap[i] * math.exp(-ts * 64.0) * 2.2
        surge = 0.0
        if hot and ts >= 0.025:
            t2 = ts - 0.025
            surge = (
                math.sin(2.0 * math.pi * 440.0 * t2) * 0.35
                + math.sin(2.0 * math.pi * 659.25 * t2) * 0.30
                + math.sin(2.0 * math.pi * 880.0 * t2) * 0.28
            ) * math.exp(-t2 * 9.5)
        out[i] = slap + surge
    out = apply_soft_clip(out, drive=1.7)
    out = normalize_mono(out, 0.90 if hot else 0.80)
    return add_arena_reverb_stereo(out, wet=0.30, tail_sec=0.14)


def synth_partner_save() -> tuple[list[float], list[float]]:
    """Dramatic 2-note rescue sting when a Tag Partner bursts off the apron for a Pin Save!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.22)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = math.sin(2.0 * math.pi * 659.25 * ts) * math.exp(-ts * 20.0) * 0.55
        if ts >= 0.065:
            t2 = ts - 0.065
            s += (math.sin(2.0 * math.pi * 987.77 * t2) * 0.65 + math.sin(2.0 * math.pi * 1318.5 * t2) * 0.30) * math.exp(-t2 * 16.0)
        out[i] = s
    out = normalize_mono(out, 0.72)
    return add_arena_reverb_stereo(out, wet=0.22, tail_sec=0.08)


def synth_miss() -> tuple[list[float], list[float]]:
    """Punchy arcade low double-buzz for missed timed kick-out / submission swings."""
    rate = SAMPLE_RATE
    n = int(rate * 0.16)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        f = 165.0 if ts < 0.075 else 124.0
        t_seg = ts if ts < 0.075 else ts - 0.075
        env = math.exp(-t_seg * 26.0)
        s = math.sin(2.0 * math.pi * f * ts) * 0.65 + math.sin(2.0 * math.pi * f * 2.0 * ts) * 0.28 + math.sin(2.0 * math.pi * f * 3.0 * ts) * 0.14
        out[i] = s * env
    out = apply_soft_clip(out, drive=1.5)
    out = normalize_mono(out, 0.70)
    return add_arena_reverb_stereo(out, wet=0.10, tail_sec=0.04)


# --- DEDICATED ARCADE MENU UI SOUNDS ---

def synth_ui_move() -> tuple[list[float], list[float]]:
    rate = SAMPLE_RATE
    n = int(rate * 0.036)
    out = [
        (math.sin(2.0 * math.pi * 680.0 * (i / rate)) * 0.65 + math.sin(2.0 * math.pi * 1360.0 * (i / rate)) * 0.25)
        * math.exp(-(i / rate) * 82.0)
        for i in range(n)
    ]
    out = normalize_mono(out, 0.44)
    return out, out


def synth_ui_confirm() -> tuple[list[float], list[float]]:
    rate = SAMPLE_RATE
    n = int(rate * 0.115)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = math.sin(2.0 * math.pi * 587.33 * ts) * math.exp(-ts * 38.0) * 0.55
        if ts >= 0.036:
            t2 = ts - 0.036
            s += (math.sin(2.0 * math.pi * 880.0 * t2) * 0.65 + math.sin(2.0 * math.pi * 1318.5 * t2) * 0.28) * math.exp(-t2 * 28.0)
        out[i] = s
    out = normalize_mono(out, 0.58)
    return add_arena_reverb_stereo(out, wet=0.14, tail_sec=0.04)


def synth_ui_cancel() -> tuple[list[float], list[float]]:
    rate = SAMPLE_RATE
    n = int(rate * 0.095)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = math.sin(2.0 * math.pi * 520.0 * ts) * math.exp(-ts * 42.0) * 0.55
        if ts >= 0.034:
            t2 = ts - 0.034
            s += math.sin(2.0 * math.pi * 340.0 * t2) * math.exp(-t2 * 34.0) * 0.62
        out[i] = s
    out = normalize_mono(out, 0.50)
    return out, out


def synth_ui_start_match() -> tuple[list[float], list[float]]:
    """Hype arcade match-launch power chord lock-in!"""
    rate = SAMPLE_RATE
    n = int(rate * 0.26)
    out = [0.0] * n
    for i in range(n):
        ts = i / rate
        s = (
            math.sin(2.0 * math.pi * 293.66 * ts) * 0.40
            + math.sin(2.0 * math.pi * 440.0 * ts) * 0.36
            + math.sin(2.0 * math.pi * 587.33 * ts) * 0.34
            + math.sin(2.0 * math.pi * 880.0 * ts) * 0.26
        ) * math.exp(-ts * 10.5)
        out[i] = s
    out = apply_soft_clip(out, drive=1.5)
    out = normalize_mono(out, 0.72)
    return add_arena_reverb_stereo(out, wet=0.25, tail_sec=0.10)


# =============================================================================
#  PHASE 3: MULTI-BAND STEREO ARENA CROWD SYSTEM (NO UNCANNY SPEECH FORMANTS)
# =============================================================================

def _synth_crowd_channel(n: int, seed: int, bands: tuple[tuple[float, float, float], ...], mod_hz: float, rate: int) -> list[float]:
    rng = random.Random(seed)
    raw = [rng.random() * 2.0 - 1.0 for _ in range(n)]
    acc = [0.0] * n
    for fc, q, gain in bands:
        flt = apply_biquad(raw, "bp", fc, q, rate)
        for i in range(n):
            acc[i] += flt[i] * gain
    if mod_hz > 0.0:
        two_pi = 2.0 * math.pi
        for i in range(n):
            ts = i / rate
            acc[i] *= 0.88 + 0.12 * math.sin(two_pi * mod_hz * ts + seed)
    return acc


def synth_crowd_bed(roar: bool = False) -> tuple[list[float], list[float]]:
    """Seamless stereo looping indoor arena crowd bed (synthesized @22050Hz -> upsampled 2x for speed)."""
    r_half = SAMPLE_RATE // 2
    dur = 3.2 if roar else 3.6
    xfade_s = int(r_half * 0.45)
    n_gen = int(r_half * dur) + xfade_s
    if roar:
        bands = ((240.0, 1.0, 0.75), (760.0, 1.3, 1.35), (1550.0, 1.2, 1.05), (2750.0, 1.1, 0.62))
        mod_hz = 0.85
    else:
        bands = ((200.0, 1.0, 0.90), (540.0, 1.4, 0.95), (1120.0, 1.3, 0.48))
        mod_hz = 0.45

    l_half = make_seamless_loop(_synth_crowd_channel(n_gen, 3101 if roar else 3001, bands, mod_hz, r_half), xfade_s)
    r_half_buf = make_seamless_loop(_synth_crowd_channel(n_gen, 3102 if roar else 3002, bands, mod_hz * 1.13, r_half), xfade_s)
    # Gentle stereo cross-feed (22%) for cohesive indoor stadium width
    n_l = len(l_half)
    ll = [l_half[i] * 0.82 + r_half_buf[i] * 0.22 for i in range(n_l)]
    rr = [r_half_buf[i] * 0.82 + l_half[i] * 0.22 for i in range(n_l)]
    left = upsample_2x_linear(ll)
    right = upsample_2x_linear(rr)
    return normalize_stereo(left, right, peak=0.72 if roar else 0.56)


def synth_crowd_pop(size: str = "med") -> tuple[list[float], list[float]]:
    """Lush stereo arena crowd cheer eruption (light / med / big) with fast swell & natural decay."""
    r_half = SAMPLE_RATE // 2
    cfg = {
        "light": (0.90, 0.14, 0.62, 3201),
        "med":   (1.30, 0.12, 0.78, 3211),
        "big":   (1.85, 0.10, 0.90, 3221),
    }[size]
    dur, atk_frac, peak, seed = cfg
    n = int(r_half * dur)
    bands = ((240.0, 1.0, 0.72), (820.0, 1.2, 1.45), (1680.0, 1.2, 1.18), (2900.0, 1.1, 0.68))
    l_raw = _synth_crowd_channel(n, seed, bands, 1.4, r_half)
    r_raw = _synth_crowd_channel(n, seed + 1, bands, 1.6, r_half)
    ll = [0.0] * n
    rr = [0.0] * n
    for i in range(n):
        p = i / n
        if p < atk_frac:
            env = math.sin((p / atk_frac) * (math.pi * 0.5))
        else:
            u = (p - atk_frac) / (1.0 - atk_frac)
            env = (1.0 - u) ** 1.45
        a = l_raw[i]
        b = r_raw[i]
        ll[i] = (a * 0.80 + b * 0.24) * env
        rr[i] = (b * 0.80 + a * 0.24) * env
    return normalize_stereo(upsample_2x_linear(ll), upsample_2x_linear(rr), peak=peak)


def synth_crowd_ooh() -> tuple[list[float], list[float]]:
    """Resonant stereo arena 'OOOHHH!!' gasp for 2.9 Near-Falls, Cage Crashes, Ladder Falls & Ref Bumps!"""
    r_half = SAMPLE_RATE // 2
    n = int(r_half * 0.95)
    # Focused warm 'OOH' vocal band (360-720 Hz) — unmistakable collective gasp!
    bands = ((310.0, 2.2, 1.15), (560.0, 2.4, 1.45), (980.0, 1.8, 0.52))
    l_raw = _synth_crowd_channel(n, 3301, bands, 0.9, r_half)
    r_raw = _synth_crowd_channel(n, 3302, bands, 1.1, r_half)
    ll = [0.0] * n
    rr = [0.0] * n
    for i in range(n):
        p = i / n
        env = (math.sin((p / 0.16) * (math.pi * 0.5)) if p < 0.16 else ((1.0 - (p - 0.16) / 0.84) ** 1.6))
        ll[i] = (l_raw[i] * 0.82 + r_raw[i] * 0.22) * env
        rr[i] = (r_raw[i] * 0.82 + l_raw[i] * 0.22) * env
    return normalize_stereo(upsample_2x_linear(ll), upsample_2x_linear(rr), peak=0.78)


def synth_crowd_boo() -> tuple[list[float], list[float]]:
    """Low stereo arena heel-heat 'BOOOOO!!' for Dirty Chokeholds, Chair Shots & DQ finishes!"""
    r_half = SAMPLE_RATE // 2
    n = int(r_half * 1.15)
    # Darker, heavier lower-mid nasal band (220-480 Hz)
    bands = ((215.0, 2.5, 1.35), (410.0, 2.8, 1.25), (690.0, 2.0, 0.45))
    l_raw = _synth_crowd_channel(n, 3401, bands, 1.8, r_half)
    r_raw = _synth_crowd_channel(n, 3402, bands, 2.1, r_half)
    ll = [0.0] * n
    rr = [0.0] * n
    for i in range(n):
        p = i / n
        env = (math.sin((p / 0.20) * (math.pi * 0.5)) if p < 0.20 else ((1.0 - (p - 0.20) / 0.80) ** 1.35))
        ll[i] = (l_raw[i] * 0.82 + r_raw[i] * 0.22) * env
        rr[i] = (r_raw[i] * 0.82 + l_raw[i] * 0.22) * env
    return normalize_stereo(upsample_2x_linear(ll), upsample_2x_linear(rr), peak=0.76)


# =============================================================================
#  PHASE 4: CLEAN-ROOM 16-BIT / 32-BIT ARCADE SYNTH-ROCK BGM TRACKS
# =============================================================================

def _midi_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _render_bgm_track(
    bpm: float,
    total_steps: int,
    bass_notes: list[int],
    lead_notes: list[int],
    chord_roots: list[int],
    kick_steps: set[int],
    snare_steps: set[int],
    hat_steps: set[int],
    looping: bool = True,
    seed: int = 1994,
) -> tuple[list[float], list[float]]:
    """Fast clean-room 16-bit/32-bit FM synth-rock tracker renderer (22050Hz -> 44100Hz stereo)."""
    r_half = SAMPLE_RATE // 2
    step_sec = (60.0 / bpm) / 4.0  # 16th note
    step_n = int(round(step_sec * r_half))
    total_n = total_steps * step_n
    rng = random.Random(seed)

    left = [0.0] * total_n
    right = [0.0] * total_n
    two_pi = 2.0 * math.pi
    sin = math.sin
    exp = math.exp

    # Pre-bake tiny crisp drum bursts (Kick, Snare, Closed Hi-Hat)
    k_len = int(r_half * 0.13)
    kick_buf = [0.0] * k_len
    ph = 0.0
    for i in range(k_len):
        ts = i / r_half
        ph += two_pi * (46.0 + 110.0 * exp(-ts * 38.0)) / r_half
        kick_buf[i] = sin(ph) * exp(-ts * 18.0) * 0.56

    sn_len = int(r_half * 0.14)
    sn_raw = [rng.random() * 2.0 - 1.0 for _ in range(sn_len)]
    sn_flt = apply_biquad(sn_raw, "bp", 1650.0, 1.1, r_half)
    snare_buf = [
        (sn_flt[i] * 0.65 + sin(two_pi * 195.0 * (i / r_half)) * 0.30) * exp(-(i / r_half) * 24.0) * 0.44
        for i in range(sn_len)
    ]

    hh_len = int(r_half * 0.042)
    hh_raw = [rng.random() * 2.0 - 1.0 for _ in range(hh_len)]
    hh_flt = apply_biquad(hh_raw, "hp", 5200.0, 0.9, r_half)
    hat_buf = [hh_flt[i] * exp(-(i / r_half) * 78.0) * 0.18 for i in range(hh_len)]

    for st in range(total_steps):
        base_i = st * step_n

        # 1. Drums
        if st in kick_steps:
            lim = min(k_len, total_n - base_i)
            for j in range(lim):
                v = kick_buf[j]
                left[base_i + j] += v
                right[base_i + j] += v
        if st in snare_steps:
            lim = min(sn_len, total_n - base_i)
            for j in range(lim):
                v = snare_buf[j]
                left[base_i + j] += v * 0.96
                right[base_i + j] += v * 1.04
        if st in hat_steps:
            lim = min(hh_len, total_n - base_i)
            for j in range(lim):
                v = hat_buf[j]
                left[base_i + j] += v * 0.85
                right[base_i + j] += v * 1.15

        # 2. Punchy FM Synth Bass (2-op Genesis/CPS-2 slap bass!)
        bn = bass_notes[st] if st < len(bass_notes) else 0
        if bn > 0:
            fb = _midi_hz(bn)
            dur_n = min(int(step_n * 1.65), total_n - base_i)
            for j in range(dur_n):
                ts = j / r_half
                env = min(1.0, j / 35.0) * exp(-ts * 9.5)
                fm = sin(two_pi * fb * 2.0 * ts) * (1.8 * exp(-ts * 18.0) + 0.35)
                v = sin(two_pi * fb * ts + fm) * env * 0.34
                left[base_i + j] += v
                right[base_i + j] += v

        # 3. Crunchy Power-Chord Rhythm Guitar / Brass Stab
        cr = chord_roots[st] if st < len(chord_roots) else 0
        if cr > 0:
            f1 = _midi_hz(cr)
            f5 = _midi_hz(cr + 7)
            f8 = _midi_hz(cr + 12)
            dur_n = min(int(step_n * 2.8), total_n - base_i)
            for j in range(dur_n):
                ts = j / r_half
                env = min(1.0, j / 60.0) * exp(-ts * 6.5)
                raw_c = (
                    sin(two_pi * f1 * ts) + 0.48 * sin(two_pi * f1 * 2.0 * ts)
                    + 0.82 * sin(two_pi * f5 * ts) + 0.38 * sin(two_pi * f5 * 2.0 * ts)
                    + 0.65 * sin(two_pi * f8 * ts)
                )
                v = math.tanh(raw_c * 1.15) * env * 0.19
                left[base_i + j] += v * 1.08
                right[base_i + j] += v * 0.92

        # 4. Heroic 16-Bit Arcade Brass/Lead Hook
        ln = lead_notes[st] if st < len(lead_notes) else 0
        if ln > 0:
            fl = _midi_hz(ln)
            dur_n = min(int(step_n * 2.6), total_n - base_i)
            for j in range(dur_n):
                ts = j / r_half
                env = min(1.0, j / 55.0) * exp(-ts * 5.2)
                vib = 1.0 + 0.006 * sin(two_pi * 5.5 * ts)
                mod = sin(two_pi * fl * 3.0 * ts) * (0.9 * exp(-ts * 12.0) + 0.25)
                v = sin(two_pi * fl * vib * ts + mod) * env * 0.21
                left[base_i + j] += v * 0.90
                right[base_i + j] += v * 1.10

    # Mild warm saturation + clean loop fade
    left = apply_soft_clip(left, drive=1.25)
    right = apply_soft_clip(right, drive=1.25)
    if not looping:
        fade = min(len(left) // 4, int(r_half * 0.55))
        for k in range(fade):
            g = 1.0 - (k / float(fade))
            left[-fade + k] *= g
            right[-fade + k] *= g
    else:
        # Tiny 12ms edge de-click for seamless loop wrap
        edge = min(260, len(left) // 8)
        for k in range(edge):
            g = k / float(edge)
            left[k] *= g
            right[k] *= g
            left[-1 - k] *= g
            right[-1 - k] *= g

    return normalize_stereo(upsample_2x_linear(left), upsample_2x_linear(right), peak=0.72)


def synth_bgm_menu() -> tuple[list[float], list[float]]:
    """132 BPM heroic 90s wrestling PPV Match-Setup arcade synth-rock loop (4 bars, 64 steps)."""
    total = 64
    # E minor -> C -> D -> E heroic arcade progression!
    bass_pat = [
        40, 0, 40, 0, 40, 0, 43, 0, 45, 0, 43, 0, 40, 0, 38, 0,
        36, 0, 36, 0, 36, 0, 38, 0, 40, 0, 38, 0, 36, 0, 35, 0,
        38, 0, 38, 0, 38, 0, 40, 0, 43, 0, 42, 0, 38, 0, 40, 0,
        40, 0, 40, 0, 43, 0, 45, 0, 47, 0, 45, 0, 43, 0, 42, 0,
    ]
    chords = [0] * total
    for idx_c, r in ((0, 52), (6, 52), (12, 55), (16, 48), (22, 48), (28, 50), (32, 50), (38, 50), (44, 52), (48, 52), (56, 55), (60, 54)):
        chords[idx_c] = r
    lead = [0] * total
    for idx_l, n in (
        (0, 64), (4, 67), (6, 71), (10, 69), (12, 67),
        (16, 72), (20, 71), (22, 67), (26, 64), (28, 67),
        (32, 69), (36, 71), (38, 74), (42, 71), (44, 69),
        (48, 76), (52, 74), (56, 71), (60, 69), (62, 67),
    ):
        lead[idx_l] = n
    kicks = {0, 6, 8, 16, 22, 24, 32, 38, 40, 48, 54, 56, 60}
    snares = {4, 12, 20, 28, 36, 44, 52, 60, 62}
    hats = {i for i in range(0, total, 2)}
    return _render_bgm_track(132.0, total, bass_pat, lead, chords, kicks, snares, hats, looping=True, seed=1991)


def synth_bgm_match() -> tuple[list[float], list[float]]:
    """142 BPM high-energy driving arcade wrestling match rock loop (8 bars, 128 steps)."""
    total = 128
    bar_d = [38, 0, 38, 38, 41, 0, 43, 0, 38, 0, 38, 0, 45, 0, 43, 41]
    bar_bb = [34, 0, 34, 34, 38, 0, 41, 0, 36, 0, 36, 0, 43, 0, 41, 38]
    bar_c = [36, 0, 36, 36, 40, 0, 43, 0, 38, 0, 38, 0, 41, 0, 40, 36]
    bar_end = [38, 0, 38, 0, 41, 0, 43, 0, 45, 0, 43, 0, 41, 0, 40, 38]
    bass = bar_d + bar_d + bar_bb + bar_c + bar_d + bar_d + bar_bb + bar_end

    chords = [0] * total
    for st, r in (
        (0, 50), (6, 53), (12, 55), (16, 50), (22, 53), (28, 55),
        (32, 46), (40, 48), (48, 48), (56, 50),
        (64, 50), (70, 53), (76, 55), (80, 50), (86, 53), (92, 55),
        (96, 46), (104, 48), (112, 50), (120, 53), (124, 55),
    ):
        chords[st] = r

    lead = [0] * total
    # Bars 1-4: rhythmic power stabs | Bars 5-8: soaring 32-bit arcade hook!
    for st, n in (
        (0, 62), (6, 65), (8, 67), (14, 65),
        (32, 70), (36, 69), (40, 67), (44, 65), (48, 67), (56, 69),
        (64, 74), (68, 72), (70, 69), (74, 65), (76, 67),
        (80, 74), (84, 77), (86, 76), (90, 74), (92, 72),
        (96, 70), (100, 72), (104, 74), (108, 72),
        (112, 74), (116, 72), (120, 69), (124, 67), (126, 65),
    ):
        lead[st] = n

    kicks = {b + k for b in range(0, total, 16) for k in (0, 3, 8, 10)}
    snares = {b + s for b in range(0, total, 16) for s in (4, 12)} | {62, 124, 126}
    hats = {i for i in range(0, total, 2)}
    return _render_bgm_track(142.0, total, bass, lead, chords, kicks, snares, hats, looping=True, seed=1993)


def synth_bgm_victory() -> tuple[list[float], list[float]]:
    """Triumphant 4.1s 1990s PPV Victory Brass & Rock Fanfare after the triple bell!"""
    total = 32
    bass = [
        43, 0, 43, 0, 47, 0, 50, 0, 48, 0, 48, 0, 50, 0, 50, 0,
        43, 0, 43, 0, 47, 0, 50, 0, 55, 0, 0, 0, 55, 0, 0, 0,
    ]
    chords = [0] * total
    for st, r in ((0, 55), (4, 55), (8, 60), (12, 62), (16, 55), (20, 59), (24, 55)):
        chords[st] = r
    lead = [0] * total
    for st, n in ((0, 67), (3, 71), (6, 74), (8, 72), (10, 71), (12, 74), (16, 79), (20, 78), (22, 74), (24, 79)):
        lead[st] = n
    kicks = {0, 4, 8, 12, 16, 20, 24}
    snares = {2, 6, 10, 14, 18, 22, 24}
    hats = {i for i in range(0, 26, 2)}
    return _render_bgm_track(126.0, total, bass, lead, chords, kicks, snares, hats, looping=False, seed=1995)


# =============================================================================
#  COMPLETE SOUND BANK MANIFEST (USED BY SoundBank DISK CACHE BUILDER)
# =============================================================================

def build_audio_manifest() -> dict[str, tuple[callable, tuple]]:
    """Return {wav_stem: (builder_fn, args)} for every stereo 44.1 kHz asset in the bank."""
    m: dict[str, tuple] = {}

    # Multi-variant core impacts & foley (eliminates machine-gun repetition!)
    for idx, p in enumerate((0.95, 1.00, 1.06)):
        m[f"whiff_{idx}"] = (synth_whiff, (11 + idx * 7, p))
        m[f"punch_1_{idx}"] = (synth_punch, (1, 101 + idx * 13, p))
        m[f"punch_2_{idx}"] = (synth_punch, (2, 121 + idx * 13, p))
        m[f"punch_3_{idx}"] = (synth_punch, (3, 141 + idx * 13, p))
        m[f"chop_{idx}"] = (synth_chop, (320 + idx * 17, p))
        m[f"slap_{idx}"] = (synth_slap, (350 + idx * 17, p))
        m[f"club_{idx}"] = (synth_club, (370 + idx * 17, p))
        m[f"body_hit_{idx}"] = (synth_body_hit, (390 + idx * 17, p))
        m[f"kick_{idx}"] = (synth_kick, (112 + idx * 19, p))
        m[f"grunt_{idx}"] = (synth_impact_grunt, (False, 401 + idx * 17, 0.92 + idx * 0.085))
        m[f"guard_block_{idx}"] = (synth_guard_block, (44 + idx * 9, p))
        m[f"mat_{idx}"] = (synth_ring_mat, ("light", 42 + idx * 11, p))
        m[f"slam_{idx}"] = (synth_ring_mat, ("standard", 99 + idx * 11, p))
        m[f"slam_heavy_{idx}"] = (synth_ring_mat, ("heavy", 199 + idx * 11, p))
        m[f"bounce_{idx}"] = (synth_ring_mat, ("bounce", 317 + idx * 11, p))
        m[f"stomp_{idx}"] = (synth_stomp, (False, 92 + idx * 13, p))
        m[f"stomp_mat_{idx}"] = (synth_stomp, (True, 192 + idx * 13, p))
        m[f"step_run_{idx}"] = (synth_step_run, (19 + idx * 7, p))
        m[f"rope_{idx}"] = (synth_rope, (33 + idx * 11, p))
        m[f"lockup_{idx}"] = (synth_lockup, (7 + idx * 11, p))
        m[f"cage_clang_{idx}"] = (synth_cage_clang, (808 + idx * 17, p))
        m[f"cage_climb_{idx}"] = (synth_cage_climb, (812 + idx * 13, p))
        m[f"ladder_climb_{idx}"] = (synth_ladder_climb, (620 + idx * 13, p))
        m[f"belt_chain_{idx}"] = (synth_belt_chain, (650 + idx * 13, p))

    for idx, p in enumerate((0.97, 1.04)):           # WRC10.2: landing layers by weight
        for wt in ("light", "heavy", "super"):
            m[f"body_thud_{wt}_{idx}"] = (synth_body_thud, (wt, 501 + idx * 17 + len(wt), p))
        m[f"ring_rattle_{idx}"] = (synth_ring_rattle, (531 + idx * 19, p))

    for idx, p in enumerate((0.97, 1.04)):
        m[f"dive_whoosh_{idx}"] = (synth_dive_whoosh, (21 + idx * 9, p))
        m[f"superkick_{idx}"] = (synth_superkick, (888 + idx * 13, p))
        m[f"grunt_heavy_{idx}"] = (synth_impact_grunt, (True, 451 + idx * 19, 0.94 + idx * 0.11))
        m[f"slam_finisher_{idx}"] = (synth_ring_mat, ("finisher", 299 + idx * 13, p))
        m[f"shoulder_bump_{idx}"] = (synth_shoulder_bump, (58 + idx * 11, p))
        m[f"corner_crash_{idx}"] = (synth_corner_crash, (66 + idx * 11, p))
        m[f"grab_{idx}"] = (synth_grab, (13 + idx * 7, p))
        m[f"lift_{idx}"] = (synth_lift, (211 + idx * 11, p))
        m[f"table_break_{idx}"] = (synth_table_break, (777 + idx * 19, p))
        m[f"chair_{idx}"] = (synth_chair_shot, (555 + idx * 13, p))
        m[f"ladder_bash_{idx}"] = (synth_ladder_bash, (630 + idx * 13, p))
        m[f"ladder_crash_{idx}"] = (synth_ladder_crash, (640 + idx * 13, p))
        m[f"parry_{idx}"] = (synth_parry, (216 + idx * 11, p))
        m[f"kickout_{idx}"] = (synth_kickout, (236 + idx * 11, p))

    # Tiered grapple mash & pin counts
    for st in range(4):
        m[f"mash_{st}"] = (synth_mash_tug, (st,))
    for cn in (1, 2, 3):
        m[f"count_{cn}"] = (synth_ref_slap, (cn,))

    # Single signature foley & UI cues
    m["tier_up"] = (synth_tier_up, ())
    m["chair_pickup"] = (synth_chair_pickup, ())
    m["ladder_pickup"] = (synth_ladder_pickup, ())
    m["ladder_setup"] = (synth_ladder_setup, ())
    m["ringout_tick"] = (synth_ringout_tick, (False,))
    m["ringout_urgent"] = (synth_ringout_tick, (True,))
    m["ref_whistle"] = (synth_ref_whistle, ())
    m["ref_bump"] = (synth_ref_bump, ())
    m["bell"] = (synth_brass_bell, (1.0,))
    m["bell_hi"] = (synth_brass_bell, (1.012,))
    m["buzzer"] = (synth_rumble_buzzer, ())
    m["rumble_tick"] = (synth_rumble_tick, (False,))
    m["rumble_tick_final"] = (synth_rumble_tick, (True,))
    m["finisher"] = (synth_finisher_sting, ())
    m["finisher_ready"] = (synth_finisher_ready, ())
    m["dizzy"] = (synth_dizzy, ())
    m["tag_slap"] = (synth_tag_slap, (False,))
    m["hot_tag"] = (synth_tag_slap, (True,))
    m["partner_save"] = (synth_partner_save, ())
    m["miss"] = (synth_miss, ())

    # Dedicated Menu UI cues
    m["ui_move"] = (synth_ui_move, ())
    m["ui_confirm"] = (synth_ui_confirm, ())
    m["ui_cancel"] = (synth_ui_cancel, ())
    m["ui_start_match"] = (synth_ui_start_match, ())

    # Phase 3: Stereo Living Arena Crowd Beds & Contextual Reactions
    m["crowd_bed_low"] = (synth_crowd_bed, (False,))
    m["crowd_bed_roar"] = (synth_crowd_bed, (True,))
    m["crowd_pop_light"] = (synth_crowd_pop, ("light",))
    m["crowd_pop_med"] = (synth_crowd_pop, ("med",))
    m["crowd_pop_big"] = (synth_crowd_pop, ("big",))
    m["crowd_ooh"] = (synth_crowd_ooh, ())
    m["crowd_boo"] = (synth_crowd_boo, ())

    # Phase 4: Clean-Room 16-Bit / 32-Bit Arcade Synth-Rock BGM
    m["bgm_menu"] = (synth_bgm_menu, ())
    m["bgm_match"] = (synth_bgm_match, ())
    m["bgm_victory"] = (synth_bgm_victory, ())

    return m
