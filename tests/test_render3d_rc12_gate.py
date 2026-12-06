"""RC12 verification gate: visual regression against stored references, every RC gate
registered in the suite, release manifest bundles the new 3D modules + assets."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main_gate() -> int:
    import visual_regression as VR
    res = VR.run(update=False)
    bad = {k: round(v, 2) for k, v in res.items() if v > VR.TOLERANCE}
    check(len(res) >= 12 and not bad, f"{len(res)} reference scenes match (regressed: {bad})")
    suite = (ROOT / "tests" / "run_all_gates.py").read_text(encoding="utf-8")
    gates = sorted(p.name for p in (ROOT / "tests").glob("test_render3d_rc*_gate.py")) + ["test_active_roster_gate.py"]
    missing = [g for g in gates if g not in suite]
    check(not missing, f"all RC gates in the suite (missing {missing})")
    import build_windows_release as BR
    need = {"render3d.mocap", "render3d.feel", "render3d.choreo", "present3d", "sim_bodies", "moderngl"}
    check(need <= set(BR.HIDDEN_IMPORTS), f"release bundles the 3D modules (missing {need - set(BR.HIDDEN_IMPORTS)})")
    for f in ("assets/anim3d/mocap_clips.npz", "assets/roster_active.json", "assets/models3d/wrestler_legend_hogan.npz"):
        check((ROOT / f).exists(), f"bundled asset present: {f}")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_windows_release.py"), "--dry-run"],
                       capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    check(r.returncode == 0, "release dry-run validates")
    print()
    if FAILS:
        print(f"RC12 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC12 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
