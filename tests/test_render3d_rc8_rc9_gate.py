"""RC8 likeness + RC9 materials gate (SIM 3D)."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "blender3d"))

import numpy as np  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def face_verts(build: str) -> np.ndarray:
    """Face vertices relative to the head joint (all bodies share the MakeHuman topology)."""
    d = np.load(ROOT / "assets" / "models3d" / f"wrestler_{build}.npz")
    names = [str(x) for x in d["joint_names"]]
    head = d["joint_pos"][names.index("head")]
    return d["body__pos"] - head


def main_gate() -> int:
    print("[RC8] likeness")
    import ast
    src = (ROOT / "tools" / "blender3d" / "export_wrestlers.py").read_text(encoding="utf-8")
    faces = ast.literal_eval(src.split("LEGEND_FACES = ", 1)[1].split("\n", 1)[0])
    from roster import ROSTER
    check(set(faces) == {r["id"] for r in ROSTER}, "a face recipe for each active legend")
    fv = {r["id"]: face_verts(f"legend_{r['id']}") for r in ROSTER}
    ref = fv["hogan"]
    mask = (ref[:, 2] > -5.0) & (ref[:, 2] < 5.0) & (ref[:, 1] > 1.0) & (np.abs(ref[:, 0]) < 4.0)
    ids = list(fv)
    rms = {(a, b): float(np.sqrt(((fv[a][mask] - fv[b][mask]) ** 2).sum(axis=1).mean()))
           for i, a in enumerate(ids) for b in ids[i + 1:]}
    close = [k for k, v in rms.items() if v < 0.06]
    print(f"    face difference: min {min(rms.values()):.2f} in, median {sorted(rms.values())[len(rms) // 2]:.2f} in")
    check(not close, f"every legend's face shape differs ({close[:3]})")
    from render3d.appearance import LEGEND_LOOKS
    check(LEGEND_LOOKS["rock"].get("tattoo") == "tribal_l", "the Rock's tribal tattoo")
    print("[RC9] materials")
    import moderngl
    import pygame
    pygame.init()
    from render3d import poses as P
    from render3d.appearance import look_for_entry
    from render3d.renderer import MAT_BOOTS, MAT_TRUNKS, _PBR, Actor, Camera, WrestlingRenderer
    from render3d import ring_spec as RS
    from roster import ROSTER_BY_ID
    check(_PBR[MAT_TRUNKS][2] > 0.5 and _PBR[MAT_BOOTS][0] < 0.3, "satin trunks, glossy leather boots")
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=(320, 400))

    def shot(look, sweat):
        a = Actor(look, P.pose(lean=4, legs=((6, 10), (-4, 8)), arms=((20, 34, 70, 0.2), (20, 34, 70, 0.2))),
                  0, 0, 0, math.radians(-82), extra={"sweat": sweat})
        cam = Camera(target=(0.0, 0.0, RS.MAT_H + 50.0), half_height=28.0, elevation_deg=14.0, azimuth_deg=-62.0)
        r.render(cam, [a], draw_world=False, clear=(0.5, 0.5, 0.5))
        return np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(400, 320, 3).astype(int)
    rock = look_for_entry(ROSTER_BY_ID["rock"], overrides={})
    import dataclasses
    plain = dataclasses.replace(rock, tattoo="none")
    diff_t = np.abs(shot(rock, 0.2) - shot(plain, 0.2)).mean()
    check(diff_t > 0.3, f"tattoo is drawn ({diff_t:.2f})")
    diff_s = np.abs(shot(rock, 0.85) - shot(rock, 0.12)).mean()
    check(diff_s > 0.3, f"sweat builds up visibly ({diff_s:.2f})")
    img = shot(rock, 0.2)
    check(np.isfinite(img).all() and img.std() > 5.0, "materials render")
    print()
    if FAILS:
        print(f"RC8/RC9 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC8/RC9 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
