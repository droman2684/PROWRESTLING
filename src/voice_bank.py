"""WRC9.1 / 9.2: voiced commentary and ring announcer from clips baked at build time.

tools/bake_voices.py speaks every fixed piece of the commentary and announcer scripts, and every
name, nickname, move and arena that can fill a slot, with the Windows speech voices, and packs
them into assets/voice/voices.npz (16 kHz mono int16, one array per clip, key "<voice>/<hash>").

A line is said by joining its clips in order: the template "{a} CONNECTS WITH {move}!!" filled for
Hogan becomes [clip("HULK HOGAN"), clip("CONNECTS WITH"), clip("ATOMIC LEG DROP")]. A slot with no
clip is skipped, and a line whose fixed text has no clip is not voiced (the ticker still shows it).

Override (decision 5): a WAV in <user data>/voice_override/<voice>/<spoken text>.wav replaces that
clip, e.g. voice_override/pbp/hulk hogan.wav (any rate, mono or stereo, 16-bit).

Voices: "pbp" the play-by-play man, "color" the colour man (the same voice, faster and higher),
"ring" the ring announcer (slower, deeper, with an arena echo).
"""
from __future__ import annotations

import hashlib
import re
import string
from pathlib import Path

try:
    from app_paths import get_resource_root as _grr
    ROOT = Path(_grr())
except Exception:
    ROOT = Path(__file__).resolve().parents[1]
BANK_PATH = ROOT / "assets" / "voice" / "voices.npz"
RATE = 16000
GAP_S = 0.07                     # between the pieces of a line
SPEAKER_VOICE = {"GORILLA": "pbp", "BRAIN": "color", "ANNOUNCER": "ring"}
VOICE_GAIN = 0.58                # the booth at 100 % (WRC10 gate: no clipping at full mix)
KEEP_CAPS = {"WWF", "WCW", "ECW", "NWO", "LOD", "DDT", "TV", "PPV", "AEW", "TNA", "DX", "HBK", "IC", "USA", "RVD",
             "AJ", "CM", "MVP", "JBL", "HHH", "NWA", "WWE", "IRS", "TKO", "KO", "RKO", "OK"}


def spoken(text: str) -> str:
    """The words a piece is spoken as: sentence case (SAPI spells out all-caps words), the
    initials and promotion names kept, the broadcast punctuation trimmed."""
    t = str(text or "").replace("—", ", ").replace("–", ", ").replace("&", " and ")
    t = re.sub(r"[!?]{2,}", "!", t)
    t = re.sub(r"\s+", " ", t).strip()
    words = []
    for w in t.split(" "):
        core = re.sub(r"[^A-Za-z0-9.']", "", w)
        if core.upper().replace(".", "") in KEEP_CAPS or ("." in core and len(core) <= 6):
            words.append(w)
        else:
            words.append(w.lower())
    return " ".join(words).strip(" ,")


def clip_key(voice: str, text: str) -> str:
    return f"{voice}/" + hashlib.sha1(spoken(text).encode("utf-8")).hexdigest()[:14]


def pieces(template: str, fmt: dict) -> list[tuple[str, str]]:
    """[("t", fixed text) | ("s", slot value)] of a filled template, in order; empty bits dropped."""
    out = []
    for lit, field, _spec, _conv in string.Formatter().parse(template):
        if lit and re.search(r"[A-Za-z0-9]", lit):
            out.append(("t", lit))
        if field:
            val = str(fmt.get(field, "") or "")
            if val:
                out.append(("s", val))
    return out


class VoiceBank:
    """The baked clips (lazy; empty when the bank is missing, so the game runs without it)."""

    def __init__(self, path: Path = BANK_PATH):
        self.path = Path(path)
        self._data = None

    def _load(self):
        if self._data is None:
            self._data = {}
            if self.path.exists():
                import numpy as np
                with np.load(self.path) as z:
                    self._data = {k: z[k] for k in z.files}
            self._data.update(load_overrides())
        return self._data

    def has(self, voice: str, text: str) -> bool:
        return clip_key(voice, text) in self._load()

    def clip(self, voice: str, text: str):
        return self._load().get(clip_key(voice, text))

    def line(self, voice: str, parts: list[tuple[str, str]]):
        """The clips of a line joined (int16 at RATE), or None when a fixed piece is missing."""
        import numpy as np
        data = self._load()
        if not data or not parts:
            return None
        gap = np.zeros(int(RATE * GAP_S), dtype=np.int16)
        chunks = []
        for kind, txt in parts:
            c = data.get(clip_key(voice, txt))
            if c is None:
                if kind == "t":
                    return None
                continue
            if chunks:
                chunks.append(gap)
            chunks.append(c)
        return np.concatenate(chunks) if chunks else None

    def __len__(self) -> int:
        return len(self._load())


def override_dir() -> Path:
    try:
        from app_paths import get_user_data_dir
        return Path(get_user_data_dir()) / "voice_override"
    except Exception:
        return ROOT / "voice_override"


def load_overrides(root: Path | None = None) -> dict:
    """key -> int16 at RATE for every <voice>/<spoken text>.wav under the override folder."""
    import wave
    import numpy as np
    out = {}
    root = Path(root) if root is not None else override_dir()
    if not root.is_dir():
        return out
    for voice in SPEAKER_VOICE.values():
        d = root / voice
        if not d.is_dir():
            continue
        for f in d.glob("*.wav"):
            try:
                with wave.open(str(f)) as w:
                    if w.getsampwidth() != 2:
                        continue
                    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
                    if w.getnchannels() > 1:
                        x = x.reshape(-1, w.getnchannels()).mean(axis=1)
                    rate = w.getframerate()
                if rate != RATE and len(x):
                    n = int(len(x) * RATE / rate)
                    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
                out[clip_key(voice, f.stem)] = np.clip(x, -32768, 32767).astype(np.int16)
            except Exception:
                continue
    return out


_BANK: VoiceBank | None = None


def bank() -> VoiceBank:
    global _BANK
    if _BANK is None:
        _BANK = VoiceBank()
    return _BANK


def to_sound(samples):
    """int16 mono at RATE -> a pygame Sound in the mixer's format (None without a mixer)."""
    import numpy as np
    import pygame
    init = pygame.mixer.get_init()
    if init is None or samples is None or len(samples) == 0:
        return None
    freq, _size, ch = init
    n = int(len(samples) * freq / RATE)
    x = np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples.astype(np.float32))
    x = np.clip(x, -32768, 32767).astype(np.int16)
    if ch == 2:
        x = np.column_stack((x, x))
    return pygame.sndarray.make_sound(np.ascontiguousarray(x))


class VoicePlayer:
    """Says each commentary line as it comes up on the ticker, on its own mixer channel, and the
    ring announcer's calls on his. Follows CommentaryEngine.current (a new line object = speak)."""

    def __init__(self, sfx=None, vb: VoiceBank | None = None):
        self.sfx = sfx
        self.vb = vb or bank()
        self._last = None
        self.spoken: list[tuple[str, str]] = []        # (voice, text) said, for tests
        self.enabled = True

    def _channel(self, which: str):
        import pygame
        if pygame.mixer.get_init() is None:
            return None
        try:
            import sfx as SFX
            idx = SFX.CH_VOICE_COMM if which == "comm" else SFX.CH_VOICE_ANN
            return pygame.mixer.Channel(idx)
        except Exception:
            return None

    def _volume(self) -> float:
        s = self.sfx

        def num(name, default):
            v = getattr(s, name, default) if s is not None else default
            return float(v) if isinstance(v, (int, float)) else default
        muted = getattr(s, "muted", False) if s is not None else False
        return VOICE_GAIN * num("commentary_volume", 1.0) * num("master_volume", 1.0) * (0.0 if muted is True else 1.0)

    def say(self, speaker: str, parts, which: str = "comm") -> bool:
        voice = SPEAKER_VOICE.get(str(speaker).upper(), "pbp")
        samples = self.vb.line(voice, parts)
        if samples is None:
            return False
        self.spoken.append((voice, " ".join(t for _k, t in parts)))
        snd = to_sound(samples)
        ch = self._channel(which)
        if snd is not None and ch is not None:
            snd.set_volume(self._volume())
            ch.play(snd)
        return True

    def update(self, comm) -> None:
        if not self.enabled or comm is None:
            return
        cur = getattr(comm, "current", None)
        if cur is None or cur is self._last:
            return
        self._last = cur
        parts = getattr(cur, "parts", None)
        if parts:
            self.say(cur.speaker, parts)

    def busy(self) -> bool:
        ch = self._channel("comm")
        return bool(ch is not None and ch.get_busy())
