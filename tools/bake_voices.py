"""WRC9.1 / 9.2: bake the commentary and ring announcer voices (Windows speech, at build time).

    python tools/bake_voices.py            # add what is missing to assets/voice/voices.npz
    python tools/bake_voices.py --list     # count the pieces, speak nothing
    python tools/bake_voices.py --fresh    # rebuild every clip

Collects every fixed piece of the scripts (commentary.py, ring_announcer.py) and every value that can
fill a slot (wrestler names and nicknames, move names, arenas), speaks each with Microsoft David
through System.Speech in one PowerShell session, then shapes the three voices: "pbp" as spoken,
"color" faster and higher, "ring" slower, deeper and with an arena echo. Clips are trimmed, kept at
16 kHz mono int16 and packed into one compressed npz (voice_bank reads it).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

VOICE_NAME = "Microsoft David Desktop"
SHAPE = {               # SAPI rate, pitch/tempo factor (>1 higher and quicker), echo
    "pbp": (1, 1.00, False),
    "color": (2, 1.14, False),
    "ring": (-2, 0.92, True),
}


def slot_values() -> dict[str, set[str]]:
    import commentary as C
    from roster import ROSTER_BY_ID
    names, nicks, moves, arenas = set(), set(), set(), set()
    for e in ROSTER_BY_ID.values():
        names.add(str(e.get("name", "")).upper())
        if e.get("nickname"):
            nicks.add(str(e["nickname"]).upper())
        if e.get("finisher"):
            moves.add(str(e["finisher"]).upper())
    try:
        from render3d import grapple_library as GL
        moves |= {str(k).upper() for k in getattr(GL, "GRAPPLE_LIBRARY", {})}
        for order in ("GRAPPLE_ORDER", "FINISHER_ORDER", "SUBMISSION_ORDER"):
            moves |= {str(k).upper() for k in getattr(GL, order, ())}
    except Exception:
        pass
    try:
        import prototype as P
        for k, v in P.PAIRED_REVERSAL_MAP.items():
            moves |= {str(k).upper(), str(v).upper()}
        for v in P.STRIKE_COUNTERS.values():
            moves |= {str(x).upper() for x in v}
        for arch in P.ARCHETYPE_MOVES.values():
            for nm, _pose in arch.get("top", {}).values():
                moves.add(str(nm).upper())
            moves |= {str(x).upper() for x in arch.get("corner", ())} | {str(x).upper() for x in arch.get("ground", ())}
    except Exception:
        pass
    moves |= {"KENDO STICK", "RING BELL HAMMER", "STEEL CHAIR", "SIGNATURE MOVE", "TABLE", "LADDER",
              "HEAD", "TORSO", "LEGS", "ARM", "BACK", "NECK",
              "HULK UP!!", "WARRIOR RUSH!!", "NEVER GIVE UP!!", "FIGHTING SURGE!!"}
    try:
        import federation3d as FED
        moves |= {str(d.get("name", "")).upper() for d in getattr(FED, "TITLE_DEFS", {}).values()}
    except Exception:
        pass
    try:
        from render3d.ring_themes import RING_THEMES
        for th in RING_THEMES:
            arenas |= {str(th["id"]).upper(), str(th["name"]).upper()}
    except Exception:
        pass
    arenas |= {"THE ARENA", "MADISON SQUARE GARDEN"}
    names |= {"THE CHALLENGER", "HIS OPPONENT"}
    return {"names": {n for n in names if n}, "nicks": {n for n in nicks if n},
            "moves": {m for m in moves if m and len(m) < 48}, "arenas": arenas}


def collect() -> dict[str, set[str]]:
    """voice -> every text it must be able to say."""
    import commentary as C
    import ring_announcer as RA
    from voice_bank import pieces
    want = {"pbp": set(), "color": set(), "ring": set()}

    def add(voice, tmpl):
        for kind, txt in pieces(tmpl, {}):
            if kind == "t":
                want[voice].add(txt)
    for choices in C.EVENT_LINES.values():
        for spk, tmpl, follow in choices:
            add("color" if str(spk).upper() == "BRAIN" else "pbp", tmpl)
            if follow:
                f_spk, _, f_txt = str(follow).partition(":")
                add("color" if f_spk.strip().upper() in ("BRAIN", "") else "pbp", f_txt.strip())
    for tmpl, follow in C.LEGEND_FINISHER_LINES.values():
        add("pbp", tmpl)
        if follow:
            add("color", str(follow).partition(":")[2].strip())
    for table in (getattr(C, "BRAIN_HEEL_FOLLOWUPS", {}), getattr(C, "BRAIN_FACE_FOLLOWUPS", {})):
        for lines in table.values():
            for f in lines:
                add("color", f)
    for tmpl in RA.all_templates():
        add("ring", tmpl)
    sv = slot_values()
    for v in ("pbp", "color"):
        want[v] |= sv["names"] | sv["arenas"]
    want["pbp"] |= sv["moves"]
    want["color"] |= sv["moves"]
    want["ring"] |= sv["names"] | sv["nicks"]
    return want


def speak_all(jobs: list[tuple[str, int, str]], tmp: Path) -> None:
    """jobs: (wav path, SAPI rate, text). One PowerShell session speaks them all."""
    lst = tmp / "jobs.tsv"
    lst.write_text("\n".join(f"{p}\t{r}\t{t.replace(chr(9), ' ')}" for p, r, t in jobs), encoding="utf-8")
    ps = tmp / "speak.ps1"
    ps.write_text(f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice('{VOICE_NAME}')
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($line in [System.IO.File]::ReadAllLines('{lst}', [System.Text.Encoding]::UTF8)) {{
    $f = $line.Split("`t")
    $s.Rate = [int]$f[1]
    $s.SetOutputToWaveFile($f[0], $fmt)
    $s.Speak($f[2])
}}
$s.SetOutputToNull()
$s.Dispose()
""", encoding="utf-8")
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps)], check=True,
                   timeout=3600)


def shape(x, factor: float, echo: bool):
    import numpy as np
    x = x.astype(np.float32)
    a = np.abs(x)
    on = np.nonzero(a > 600)[0]
    if len(on):
        x = x[max(0, on[0] - 400): min(len(x), on[-1] + 1200)]
    if abs(factor - 1.0) > 1e-3:
        n = int(len(x) / factor)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    if echo:
        y = np.zeros(len(x) + 3200, dtype=np.float32)
        y[:len(x)] += x
        y[1440:1440 + len(x)] += 0.34 * x
        y[2880:2880 + len(x)] += 0.14 * x
        x = y
    peak = float(np.abs(x).max()) or 1.0
    x = x * min(1.0, 29000.0 / peak)
    return np.clip(x, -32768, 32767).astype(np.int16)


def main() -> int:
    import numpy as np
    import voice_bank as VB
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    want = collect()
    total = sum(len(v) for v in want.values())
    print(f"pieces: pbp {len(want['pbp'])}, color {len(want['color'])}, ring {len(want['ring'])} ({total})")
    if a.list:
        return 0
    have = {}
    if VB.BANK_PATH.exists() and not a.fresh:
        with np.load(VB.BANK_PATH) as z:
            have = {k: z[k] for k in z.files}
    jobs, keys = [], []
    tmp = Path(tempfile.mkdtemp(prefix="voices_"))
    for voice, texts in want.items():
        for t in sorted(texts):
            k = VB.clip_key(voice, t)
            if k in have:
                continue
            p = tmp / f"{len(jobs):05d}.wav"
            jobs.append((str(p), SHAPE[voice][0], VB.spoken(t)))
            keys.append((k, voice))
    print(f"to speak: {len(jobs)}")
    if jobs:
        speak_all(jobs, tmp)
    for (path, _r, _t), (k, voice) in zip(jobs, keys):
        try:
            with wave.open(path) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        except Exception as exc:
            print(f"  missing {path}: {exc}")
            continue
        _rate, factor, echo = SHAPE[voice]
        have[k] = shape(x, factor, echo)
    # drop clips no script uses any more
    live = {VB.clip_key(v, t) for v, ts in want.items() for t in ts}
    have = {k: v for k, v in have.items() if k in live}
    VB.BANK_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(VB.BANK_PATH, **have)
    secs = sum(len(v) for v in have.values()) / VB.RATE
    print(f"bank: {len(have)} clips, {secs / 60:.1f} min of speech, {VB.BANK_PATH.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
