"""Learn a front kick from a reference animation (a skinned GLB holding a kick clip, e.g. Meshy's
"Simple_Kick") and write it as a time-normalised profile the live renderer plays:
src/render3d/kick_ref.py.

    .venv\\Scripts\\python tools\\learn_kick.py <reference.glb | joints.json> [--action Simple_Kick]
                                                [--blender <blender.exe>]

A .glb is sampled in Blender (the named action, every frame, each bone's head in world space; mixamo
prefixes dropped) to <glb>.<action>.json next to it; a .json from an earlier run is read directly.

Measured along the kick's line (forward = the kicking foot's guard position -> where it reaches
furthest), relative to the guard pose, and scaled so the reference's leg (hip -> ankle) is 1.0:
    ank_x/y/z   kicking ankle offset from its guard position, relative to the kicking hip
    knee_x/y/z  kicking knee relative to the kicking hip (absolute: the leg's pole)
    toe_x/y/z   the foot's direction (ankle -> toe, unit): the sole or the ball leading
    lean        torso pitch change (degrees, - = leaning back)
    hip         hip-line turn (degrees, + = the kicking side forward)
    fwd / dz    pelvis travel forward / up, in leg lengths (the reference steps through and travels;
                the game uses a part of it)
    lh_* / rh_* each hand relative to its own shoulder, in leg lengths (the arm counter-swing)
The clip is trimmed to the kick (from the first movement to the kicking foot back on the mat plus a
short settle), and warped so full extension lands at PEAK_U (inside the game's hit window) and the
end at 1.0; every column eases back to its guard value at the end.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "render3d" / "kick_ref.py"
PEAK_U = 0.42
SAMPLES = 29
SETTLE_S = 0.30                 # kept after the kicking foot lands

BLENDER_SCRIPT = r'''
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
glb, act_name, out_path = argv[0], argv[1], argv[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
ad = arm.animation_data
for t in list(ad.nla_tracks):
    t.mute = True
ad.action = bpy.data.actions[act_name]
f0, f1 = ad.action.frame_range
sc = bpy.context.scene
out = {"fps": sc.render.fps, "frames": []}
f = f0
while f <= f1 + 1e-6:
    sc.frame_set(int(f), subframe=f - int(f))
    out["frames"].append({pb.name.split(":")[-1]: [list(arm.matrix_world @ pb.head)] for pb in arm.pose.bones})
    f += 1.0
json.dump(out, open(out_path, "w"))
'''


def sample_glb(glb: Path, action: str, blender: str) -> Path:
    js = glb.with_name(f"{glb.stem}.{action}.json")
    script = glb.with_name(f"{glb.stem}.extract.py")
    script.write_text(BLENDER_SCRIPT, encoding="utf-8")
    subprocess.run([blender, "-b", "--factory-startup", "--python", str(script), "--", str(glb), action, str(js)],
                   check=True, capture_output=True)
    return js


def _canon(name: str) -> str:
    return {"neck": "Neck", "head_end": "HeadTop_End"}.get(name, name)


def measure(js: Path) -> dict:
    d = json.loads(js.read_text(encoding="utf-8"))
    F = [{_canon(k): v for k, v in fr.items()} for fr in d["frames"]]
    fps = float(d["fps"])
    P = lambda f, n: np.array(F[f][n][0], float)
    up = np.array((0.0, 0.0, 1.0))
    n = len(F)
    lift = {sd: max(P(f, sd + "Foot")[2] for f in range(n)) - P(0, sd + "Foot")[2] for sd in ("Left", "Right")}
    kl = max(lift, key=lift.get)
    L = float(np.linalg.norm(P(0, kl + "Leg") - P(0, kl + "UpLeg")) + np.linalg.norm(P(0, kl + "Foot") - P(0, kl + "Leg")))
    rel = lambda f, a: P(f, a) - P(f, kl + "UpLeg")
    reach = [float(np.linalg.norm(rel(f, kl + "Foot")[:2])) + max(0.0, rel(f, kl + "Foot")[2]) for f in range(n)]
    pk = int(np.argmax(reach))
    fwd = rel(pk, kl + "Foot") - rel(0, kl + "Foot")
    fwd[2] = 0.0
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    loc = lambda v: np.array((v @ right, v @ fwd, v @ up)) / L

    def pitch(f):
        v = P(f, "Neck") - P(f, "Hips")
        return math.degrees(math.atan2(float(v @ fwd), float(v @ up)))

    def yaw(f):
        v = P(f, "RightUpLeg") - P(f, "LeftUpLeg")
        a = math.degrees(math.atan2(float(v @ fwd), float(v @ right)))
        return a if kl == "Right" else -a
    # trim: first movement .. foot down + settle
    a0 = P(0, kl + "Foot")
    start = 0
    for f in range(n):
        if np.linalg.norm(P(f, kl + "Foot") - a0) * 72.0 / (L * 2.1) > 0.8 or abs(yaw(f) - yaw(0)) > 6.0:
            start = max(0, f - 2)
            break
    land = n - 1
    for f in range(pk + 1, n):
        if (P(f, kl + "Foot")[2] - a0[2]) / L < 0.03:
            land = f
            break
    end = min(n - 1, land + int(round(SETTLE_S * fps)))
    s0 = start
    rows = []
    for f in range(start, end + 1):
        r = {"t": (f - s0) / fps}
        ank = loc(rel(f, kl + "Foot") - rel(s0, kl + "Foot"))
        knee = loc(rel(f, kl + "Leg"))
        toe = P(f, kl + "ToeBase") - P(f, kl + "Foot")
        toe = loc(toe) / max(1e-6, float(np.linalg.norm(loc(toe))))
        r.update({"ank_x": ank[0], "ank_y": ank[1], "ank_z": ank[2],
                  "knee_x": knee[0], "knee_y": knee[1], "knee_z": knee[2],
                  "toe_x": toe[0], "toe_y": toe[1], "toe_z": toe[2],
                  "lean": pitch(f) - pitch(s0), "hip": yaw(f) - yaw(s0)})
        pel = loc(P(f, "Hips") - P(s0, "Hips"))
        r.update({"fwd": pel[1], "dz": pel[2]})
        for side, key in (("Left", "lh"), ("Right", "rh")):
            hv = loc(P(f, side + "Hand") - P(f, side + "Arm"))
            h0 = loc(P(s0, side + "Hand") - P(s0, side + "Arm"))
            r[key + "_x"], r[key + "_y"], r[key + "_z"] = (hv - h0)
        rows.append(r)
    t_pk = (pk - s0) / fps
    t_end = rows[-1]["t"]
    # ease every offset column back to guard over the last third
    guard = {k: rows[0][k] for k in rows[0]}
    n_tail = max(1, len(rows) // 3)
    for i, r in enumerate(rows[-n_tail:]):
        k = (i + 1) / n_tail
        e = k * k * (3.0 - 2.0 * k)
        for key in r:
            if key != "t" and not key.startswith("knee") and not key.startswith("toe"):
                r[key] = r[key] * (1.0 - e)
            elif key != "t":
                r[key] = r[key] + (guard[key] - r[key]) * e

    def warp(t):
        return PEAK_U * t / t_pk if t <= t_pk else PEAK_U + (1.0 - PEAK_U) * (t - t_pk) / (t_end - t_pk)
    tw = np.array([warp(r["t"]) for r in rows])
    us = np.linspace(0.0, 1.0, SAMPLES)
    keys = [k for k in rows[0] if k != "t"]
    table = {k: [round(float(np.interp(u, tw, [r[k] for r in rows])), 3) for u in us] for k in keys}
    table["u"] = [round(float(u), 3) for u in us]
    info = {"fps": fps, "leg": kl, "start_s": round(start / fps, 3), "peak_s": round(pk / fps, 3),
            "land_s": round(land / fps, 3), "end_s": round(end / fps, 3)}
    return {"table": table, "info": info}


def write(res: dict, src: str) -> None:
    t = res["table"]
    order = ["u"] + [k for k in t if k != "u"]
    lines = [f'"""Generated by tools/learn_kick.py from {src} - do not edit by hand.',
             "",
             "A front kick, time-normalised (u: 0 guard .. PEAK_U full extension .. 1 back in guard), along the",
             "kick's line, lengths in leg lengths (hip -> ankle = 1). See tools/learn_kick.py for the columns.",
             f"Reference: {res['info']}",
             '"""',
             f"PEAK_U = {PEAK_U}",
             "FRONT = {"]
    for k in order:
        lines.append(f'    "{k}": {t[k]},')
    lines.append("}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv) -> None:
    src = Path(argv[0])
    blender = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    action = "Simple_Kick"
    if "--blender" in argv:
        blender = argv[argv.index("--blender") + 1]
    if "--action" in argv:
        action = argv[argv.index("--action") + 1]
    js = sample_glb(src, action, blender) if src.suffix.lower() == ".glb" else src
    res = measure(js)
    write(res, f"{src.name} ({action})")
    print("wrote", OUT, res["info"])


if __name__ == "__main__":
    main(sys.argv[1:])
