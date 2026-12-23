"""WRC34: the player's own music and screen pictures, in folders beside the saves.

    music/wrestlers/   one song per wrestler. Named after him ("Hulk Hogan.mp3", "hogan.ogg") it is his at
                       once; any other name can be picked in ROSTER > ENTRANCE THEME.
    music/match/       songs to play during matches, shuffled.
    titantron/         a picture or animated GIF per wrestler, named the same way.

songs.json in music/ remembers how loud each song is (they are levelled to the game's own music) and the
second a wrestler's song starts at. The game's files are never touched, and the installer never touches these.
"""
from __future__ import annotations

import json
import re
import shutil
import threading
from pathlib import Path

SONG_TYPES = (".mp3", ".ogg", ".wav", ".flac")
PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
FILE = "file:"                      # an entrance_theme that is a song in music/wrestlers
LEVEL_RMS = 0.13                    # tools/bake_music.py: how loud the game's own tracks are
START_MAX_S = 240
README = """Your own music and pictures for Empire Sports Pro Wrestling

music\\wrestlers   Entrance music. Name a song after a wrestler (Hulk Hogan.mp3, undertaker.ogg)
                  and it plays for that wrestler. Any other name: pick it in ROSTER > ENTRANCE THEME.
music\\match       Songs to play during matches, in shuffled order.
titantron         A picture or animated GIF for the big screen, named after the wrestler.

Songs: MP3, OGG, WAV or FLAC.   Pictures: PNG, JPG, GIF, BMP or WEBP (twice as wide as high fits best).
"""
_lock = threading.Lock()


def root() -> Path:
    from app_paths import get_user_data_dir
    return Path(get_user_data_dir())


def songs_dir() -> Path:
    return root() / "music" / "wrestlers"


def match_dir() -> Path:
    return root() / "music" / "match"


def pictures_dir() -> Path:
    return root() / "titantron"


def make_folders() -> None:
    """Create the empty folders and the note that says what goes in them (the game does, on start-up)."""
    try:
        for d in (songs_dir(), match_dir(), pictures_dir()):
            d.mkdir(parents=True, exist_ok=True)
        note = root() / "music" / "READ ME.txt"
        if not note.exists():
            note.write_text(README, encoding="utf-8")
    except OSError:
        pass


def _files(folder: Path, types) -> list[Path]:
    try:
        return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in types),
                      key=lambda p: p.name.lower())
    except OSError:
        return []


def songs() -> list[Path]:
    return _files(songs_dir(), SONG_TYPES)


def match_songs() -> list[Path]:
    return _files(match_dir(), SONG_TYPES)


def _plain(s) -> str:
    s = re.sub(r"[^a-z0-9]", "", str(s or "").lower())
    return s[3:] if s.startswith("the") and len(s) > 6 else s


def names_of(wid: str) -> set[str]:
    """What a file may be called to be this wrestler's: his id or his name."""
    import roster
    ent = roster.ROSTER_BY_ID.get(str(wid)) or {}
    return {n for n in (_plain(wid), _plain(ent.get("name"))) if n}


def _named_after(wid: str, files: list[Path]) -> Path | None:
    want = names_of(wid)
    return next((p for p in files if _plain(p.stem) in want), None)


def song_of(wid: str) -> Path | None:
    """The player's song for a wrestler: the one picked in the roster editor, or the one named after him.
    A game theme picked in the editor wins over a file name."""
    import roster
    ent = roster.ROSTER_BY_ID.get(str(wid)) or {}
    pick = str(ent.get("entrance_theme") or "")
    if pick.startswith(FILE):
        p = songs_dir() / Path(pick[len(FILE):]).name
        if p.is_file():
            return p
    elif pick:
        return None
    return _named_after(wid, songs())


def picture_of(wid: str) -> Path | None:
    return _named_after(wid, _files(pictures_dir(), PICTURE_TYPES))


# --- songs.json -----------------------------------------------------------------------------------
def _book() -> dict:
    try:
        d = json.loads((root() / "music" / "songs.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_book(d: dict) -> None:
    try:
        p = root() / "music" / "songs.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, indent=1), encoding="utf-8")
    except OSError:
        pass


def start_of(wid: str) -> int:
    """The second his song starts at (0: the beginning)."""
    try:
        return max(0, min(START_MAX_S, int(_book().get("start", {}).get(str(wid), 0))))
    except Exception:
        return 0


def set_start(wid: str, seconds: int) -> int:
    with _lock:
        d = _book()
        v = max(0, min(START_MAX_S, int(seconds)))
        d.setdefault("start", {})[str(wid)] = v
        _save_book(d)
    return v


def _stamp(p: Path) -> str:
    st = p.stat()
    return f"{p.parent.name}/{p.name}|{st.st_size}|{int(st.st_mtime)}"


def level(p: Path, measure: bool = True) -> float:
    """What to multiply a song's volume by so it is as loud as the game's own music. Measured once."""
    try:
        key = _stamp(p)
        got = _book().get("level", {}).get(key)
        if got is not None:
            return float(got)
        if not measure:
            return 0.6
        import numpy as np
        import pygame
        if not pygame.mixer.get_init():
            return 0.6
        a = pygame.sndarray.array(pygame.mixer.Sound(str(p))).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(a * a))) if a.size else 0.0
        v = round(max(0.15, min(2.0, LEVEL_RMS / rms)), 3) if rms > 1e-4 else 1.0
        with _lock:
            d = _book()
            d.setdefault("level", {})[key] = v
            _save_book(d)
        return v
    except Exception:
        return 0.6


def measure_all() -> None:
    """Level every song in the background, so no match waits for it."""
    def work():
        for p in songs() + match_songs():
            level(p)
    if songs() or match_songs():
        threading.Thread(target=work, daemon=True, name="song-levels").start()


# --- adding files ---------------------------------------------------------------------------------
def playable(p: Path) -> bool:
    """Whether the game can stream this song (a renamed M4A or a broken file can not)."""
    import pygame
    if Path(p).suffix.lower() not in SONG_TYPES:
        return False
    if not pygame.mixer.get_init():
        return True
    try:
        pygame.mixer.Sound(str(p))
        return True
    except Exception:
        return False


def _copy_in(src: Path, folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    dst = folder / name
    if dst.exists() and src.resolve() == dst.resolve():
        return dst
    if dst.exists() and dst.read_bytes() != src.read_bytes():
        n = 2
        while (folder / f"{Path(name).stem} {n}{Path(name).suffix}").exists():
            n += 1
        dst = folder / f"{Path(name).stem} {n}{Path(name).suffix}"     # never over a song already there
    shutil.copyfile(src, dst)
    return dst


def add_song(wid: str, src) -> str:
    """Copy a song into music/wrestlers and make it his. Returns its file name; ValueError says why not."""
    import roster_store as RS
    src = Path(src)
    if src.suffix.lower() not in SONG_TYPES:
        raise ValueError("SONGS MUST BE MP3, OGG, WAV OR FLAC")
    if not src.is_file() or not playable(src):
        raise ValueError("THAT SONG CAN NOT BE PLAYED")
    dst = _copy_in(src, songs_dir(), src.name)
    RS.edit(wid, "entrance_theme", FILE + dst.name)
    level(dst)
    return dst.name


def add_picture(wid: str, src) -> str:
    """Copy a picture into titantron/ under his id. His earlier picture is kept under a spare name."""
    import pygame
    src = Path(src)
    if src.suffix.lower() not in PICTURE_TYPES:
        raise ValueError("PICTURES MUST BE PNG, JPG, GIF, BMP OR WEBP")
    try:
        pygame.image.load(str(src))
    except Exception:
        raise ValueError("THAT PICTURE CAN NOT BE OPENED") from None
    old = picture_of(wid)
    if old is not None and old.resolve() != src.resolve():
        n = 1
        while (old.parent / f"old {n} {old.name}").exists():
            n += 1
        old.rename(old.parent / f"old {n} {old.name}")
    return _copy_in(src, pictures_dir(), f"{wid}{src.suffix.lower()}").name


def add_file(wid: str, src) -> str:
    """A file dropped on the roster screen: a song or a picture. Returns what to tell the player."""
    if Path(src).suffix.lower() in PICTURE_TYPES:
        return f"ON THE BIG SCREEN: {add_picture(wid, src)}".upper()
    return f"ENTRANCE MUSIC: {add_song(wid, src)}".upper()


def ask_file(title: str, types) -> str:
    """Windows' own Open dialog. "" when nothing was picked."""
    import os
    if os.name != "nt" or os.environ.get("SDL_VIDEODRIVER") == "dummy":
        return ""
    import ctypes
    from ctypes import wintypes as W

    class OFN(ctypes.Structure):
        _fields_ = [("lStructSize", W.DWORD), ("hwndOwner", W.HWND), ("hInstance", W.HINSTANCE),
                    ("lpstrFilter", W.LPCWSTR), ("lpstrCustomFilter", W.LPWSTR), ("nMaxCustFilter", W.DWORD),
                    ("nFilterIndex", W.DWORD), ("lpstrFile", W.LPWSTR), ("nMaxFile", W.DWORD),
                    ("lpstrFileTitle", W.LPWSTR), ("nMaxFileTitle", W.DWORD), ("lpstrInitialDir", W.LPCWSTR),
                    ("lpstrTitle", W.LPCWSTR), ("Flags", W.DWORD), ("nFileOffset", W.WORD),
                    ("nFileExtension", W.WORD), ("lpstrDefExt", W.LPCWSTR), ("lCustData", W.LPARAM),
                    ("lpfnHook", W.LPVOID), ("lpTemplateName", W.LPCWSTR), ("pvReserved", W.LPVOID),
                    ("dwReserved", W.DWORD), ("FlagsEx", W.DWORD)]
    pat = ";".join("*" + t for t in types)
    buf = ctypes.create_unicode_buffer(4096)
    filt = ctypes.create_unicode_buffer(f"{title}\0{pat}\0\0")
    o = OFN()
    o.lStructSize = ctypes.sizeof(OFN)
    try:
        import pygame
        o.hwndOwner = pygame.display.get_wm_info().get("window")
    except Exception:
        pass
    o.lpstrFilter = ctypes.cast(filt, W.LPCWSTR)
    o.lpstrFile = ctypes.cast(buf, W.LPWSTR)
    o.nMaxFile = len(buf)
    o.lpstrTitle = title
    o.Flags = 0x00080000 | 0x00001000 | 0x00000800 | 0x00000008     # explorer, file / path must exist, keep the folder
    try:
        return buf.value if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(o)) else ""
    except Exception:
        return ""
