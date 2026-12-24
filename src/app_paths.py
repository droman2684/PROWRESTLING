"""RC6: Crash-Safe Config Paths, Frozen Standalone Bundle Discovery & Exception Logger.

Ensures Front Page Sports: Pro Wrestling runs reliably both in a local developer checkout AND
inside a standalone Windows PyInstaller `--onedir` package (even if installed into a read-only
Program Files folder by falling back automatically to `%LOCALAPPDATA%\\FrontPageSportsProWrestling`).
"""

from __future__ import annotations

import datetime
import os
import sys
import traceback


APP_FOLDER_NAME = "FrontPageSportsProWrestling"


def is_frozen_bundle() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_resource_root() -> str:
    """Return the root folder containing `assets/` (works in dev checkout & PyInstaller bundles)."""
    if is_frozen_bundle():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and os.path.isdir(meipass):
            return os.path.abspath(meipass)
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


_WRITABLE: set = set()


def _dir_is_writable(path: str) -> bool:
    """WRC42.2: a folder that took the probe file once is not asked again: the big screen, the music and the
    settings come here several times a frame, and a slow disk stopped the entrance for up to 0.1 s."""
    if path in _WRITABLE and os.path.isdir(path):
        return True
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_probe.tmp")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        _WRITABLE.add(path)
        return True
    except OSError:
        return False


def get_user_data_dir(preferred_dir: str | None = None) -> str:
    """Return a guaranteed writable directory for saves, settings, custom legends & crash logs.
    FPSPW_USER_DIR (WRC15) points it elsewhere: playtests and gates keep the player's saves untouched."""
    override = os.environ.get("FPSPW_USER_DIR")
    if override and _dir_is_writable(override):
        return os.path.abspath(override)
    if preferred_dir and _dir_is_writable(preferred_dir):
        return os.path.abspath(preferred_dir)
    if not is_frozen_bundle():
        dev_root = get_resource_root()
        if _dir_is_writable(dev_root):
            return dev_root
    else:
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if _dir_is_writable(exe_dir):
            return exe_dir

    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    fallback = os.path.join(local_app, APP_FOLDER_NAME)
    os.makedirs(fallback, exist_ok=True)
    return os.path.abspath(fallback)


def resolve_save_path(filename: str, base_dir: str | None = None) -> str:
    return os.path.join(get_user_data_dir(base_dir), filename)


def get_user_data_path(filename: str) -> str:
    """The settings / save file `filename` in the user data folder (audio, feel, difficulty and graphics
    settings ask for it; before WRC15 it was missing and they fell back to a path beside the code)."""
    return resolve_save_path(filename)


# WRC2.5: things a crash report should say (GPU, screen, match state), registered by the game.
# Each provider returns a short string; a provider that fails is reported as such, never raised.
_CRASH_CONTEXT: dict = {}


def set_crash_context(key: str, provider) -> None:
    """Register (or with None, remove) a callable whose text goes into crash reports under `key`."""
    if provider is None:
        _CRASH_CONTEXT.pop(key, None)
    else:
        _CRASH_CONTEXT[key] = provider


def crash_context_text() -> str:
    lines = []
    for key, provider in list(_CRASH_CONTEXT.items()):
        try:
            val = provider() if callable(provider) else provider
        except Exception as exc:              # a broken provider must not hide the real crash
            val = f"<unavailable: {type(exc).__name__}: {exc}>"
        lines.append(f"{key}: {val}")
    return "".join(line + "\n" for line in lines)


def write_crash_report(exc_type, exc_value, exc_tb, log_dir: str | None = None) -> str:
    """Persist a timestamped crash trace so standalone desktop users get an actionable log."""
    target_dir = get_user_data_dir(log_dir)
    log_path = os.path.join(target_dir, "crash_report.log")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        from version import __version__
    except Exception:
        __version__ = "unknown"
    body = (
        f"=== Empire Sports Pro Wrestling {__version__} Crash Report ({stamp}) ===\n"
        f"Python: {sys.version}\n"
        f"Frozen: {is_frozen_bundle()}\n"
        + crash_context_text()
        + "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        + "\n"
    )
    try:
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(body)
    except OSError:
        pass
    return log_path


def install_crash_handler(log_dir: str | None = None) -> None:
    prev_hook = sys.excepthook

    def _hook(exc_type, exc_value, exc_tb) -> None:
        write_crash_report(exc_type, exc_value, exc_tb, log_dir=log_dir)
        prev_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook
