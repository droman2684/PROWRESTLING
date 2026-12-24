"""WRC40.4: ask Windows to run this program at full speed.

On a processor with fast and slow cores (Intel 12th generation on), Windows 11 may move a program it takes for
background work to the slow ones, where the posing code takes 2.6x as long: a four-man match fell to 43 fps.
This opts out of that ("power throttling") and asks for a little more than normal priority. It changes only
this process, needs no rights, lasts until it ends, and does nothing on other systems."""
from __future__ import annotations

import sys

_PROCESS_POWER_THROTTLING = 4
_EXECUTION_SPEED = 0x1
_ABOVE_NORMAL = 0x8000


def full_speed() -> bool:
    """True when Windows accepted it."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes as W

        class State(ctypes.Structure):
            _fields_ = [("Version", W.ULONG), ("ControlMask", W.ULONG), ("StateMask", W.ULONG)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = W.HANDLE
        k.SetPriorityClass.argtypes = (W.HANDLE, W.DWORD)
        k.SetProcessInformation.argtypes = (W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD)
        me = k.GetCurrentProcess()
        st = State(1, _EXECUTION_SPEED, 0)            # we decide about execution speed: never throttled
        ok = bool(k.SetProcessInformation(me, _PROCESS_POWER_THROTTLING, ctypes.byref(st), ctypes.sizeof(st)))
        return bool(k.SetPriorityClass(me, _ABOVE_NORMAL)) and ok
    except Exception:
        return False
