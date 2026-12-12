"""WRC6.5 gate: paired-move contact within 3 cm at key frames (tools/contact_audit.py).

Every grapple in render3d.grapple_library, on five attacker / victim body pairs (light on heavy,
heavy on light), at every keyframe:

  full grip (grip_w ~ 1)   each attacker hand within 3 cm of the victim's skin    >= 99%, none over 10 cm
                           (the few misses: a light man's arms around a heavy body, e.g. Bret lifting Vader)
  measured stepping each move at 60 fps with its grip memory, as the game plays it
  victim laid on the mat   lowest skinned point within 3 cm of the mat            >= 98%
                           (a bounce keyframe may leave the mat; it may not sink into it)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import contact_audit as CA
    r = CA.audit(verbose=False)
    hn, mn = max(1, r["hand_n"]), max(1, r["mat_n"])
    check(r["hand_n"] > 500, f"{r['hand_n']} gripping hands measured")
    check(r["hand_within_3cm"] >= 0.99 * hn,
          f"hands on the victim's skin within 3 cm: {r['hand_within_3cm']}/{r['hand_n']} (>= 99%; before WRC6.5 only 64% of hands were within 3 cm even of their sockets)")
    check(r["hand_max_cm"] <= 10.0, f"worst gripping hand {r['hand_max_cm']:.1f} cm off the skin (<= 10)")
    check(r["mat_within_3cm"] >= 0.98 * mn, f"victims laid on the mat within 3 cm: {r['mat_within_3cm']}/{r['mat_n']} (>= 98%)")
    for w in r["worst"][:5]:
        print(f"    {w['err_cm']:5.1f} cm {w['kind']} {w['gid']} {w['pair']} p={w['p']} {w['side']}")
    print(f"\nWRC6.5 CONTACT GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
