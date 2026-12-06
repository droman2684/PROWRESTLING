"""Learn a straight punch from a reference animation (a skinned GLB with a punch clip, e.g. Meshy's
"Right_Jab_from_Guard") and write it as a small time-normalised profile the live renderer plays:
src/render3d/punch_ref.py.

    .venv\\Scripts\\python tools\\learn_punch.py <reference.glb | joints.json> [--blender <blender.exe>]

A .glb is first sampled in Blender (every frame: each bone's head in world space -> joints.json next
to the output); a joints.json from an earlier run is read directly.

What is measured, along the punch's own line (forward = guard fist -> fully extended fist), relative
to the guard pose at the start, and scaled to a 72-inch figure:
    ext        how far the fist has travelled from guard to full extension (0..1)
    sh / hip   shoulder-line and hip-line turn (degrees; + turns the punching side forward)
    fwd / dz   pelvis forward travel and height change (inches): the weight going in, the dip and bob
    lead/rear  lead and rear foot forward travel (the step in and back out)
    elbow      punching elbow height change (the elbow comes up behind a straight punch)
    path       the fist's height off the straight guard->target line (the low return path)
    head       head drop (the chin tucked behind the shoulder)
The timeline is warped so the reference's full extension lands at PEAK_U (the game's contact point)
and the end of its settle back into guard at 1.0.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "render3d" / "punch_ref.py"
PEAK_U = 0.40                   # where full extension lands in the game's (normalised) punch
SAMPLES = 25

BLENDER_SCRIPT = r'''
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=argv[0])
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
f0, f1 = arm.animation_data.action.frame_range
sc = bpy.context.scene
out = {"fps": sc.render.fps, "frames": []}
f = f0
while f <= f1 + 1e-6:
    sc.frame_set(int(f), subframe=f - int(f))
    out["frames"].append({pb.name: [list(arm.matrix_world @ pb.head), list(arm.matrix_world @ pb.tail)]
                          for pb in arm.pose.bones})
    f += 1.0
json.dump(out, open(argv[1], "w"))
'''


def sample_glb(glb: Path, blender: str) -> Path:
    js = glb.with_suffix(".joints.json")
    script = js.with_suffix(".extract.py")
    script.write_text(BLENDER_SCRIPT, encoding="utf-8")
    subprocess.run([blender, "-b", "--factory-startup", "--python", str(script), "--", str(glb), str(js)],
                   check=True, capture_output=True)
    return js


def measure(js: Path) -> dict:
    d = json.loads(js.read_text(encoding="utf-8"))
    F, fps = d["frames"], float(d["fps"])
    P = lambda f, n: np.array(F[f][n][0], float)
    up = np.array((0.0, 0.0, 1.0))
    H = P(0, "head_end")[2] - min(P(0, "LeftToeBase")[2], P(0, "RightToeBase")[2])
    s = 72.0 / H
    reach = [float(np.linalg.norm(P(f, "RightHand") - P(f, "RightArm"))) for f in range(len(F))]
    pk = int(np.argmax(reach))
    fwd = P(pk, "RightHand") - P(0, "RightHand")
    fwd[2] = 0.0
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    loc = lambda v: np.array(((v @ right), (v @ fwd), (v @ up))) * s

    def yaw(a, b, f):
        v = P(f, b) - P(f, a)
        return math.degrees(math.atan2(float(v @ fwd), float(v @ right)))
    # the lead foot: the one further forward in guard
    lead, rear = ("LeftFoot", "RightFoot") if loc(P(0, "LeftFoot"))[1] > loc(P(0, "RightFoot"))[1] else ("RightFoot", "LeftFoot")
    g_f = loc(P(0, "RightHand") - P(0, "RightArm"))
    p_f = loc(P(pk, "RightHand") - P(pk, "RightArm"))
    rows = []
    for f in range(len(F)):
        rel = loc(P(f, "RightHand") - P(f, "RightArm"))
        ext = float(np.clip((reach[f] - reach[0]) / (reach[pk] - reach[0]), 0.0, 1.0))
        line = g_f + (p_f - g_f) * ext                     # where a straight guard -> target path would be
        rows.append({
            "t": f / fps,
            "ext": ext,
            "sh": yaw("LeftArm", "RightArm", f) - yaw("LeftArm", "RightArm", 0),
            "hip": yaw("LeftUpLeg", "RightUpLeg", f) - yaw("LeftUpLeg", "RightUpLeg", 0),
            "fwd": float(loc(P(f, "Hips") - P(0, "Hips"))[1]),
            "dz": float(loc(P(f, "Hips") - P(0, "Hips"))[2]),
            "lead": float(loc(P(f, lead) - P(0, lead))[1]),
            "rear": float(loc(P(f, rear) - P(0, rear))[1]),
            "elbow": float(loc(P(f, "RightForeArm") - P(f, "RightArm"))[2] - loc(P(0, "RightForeArm") - P(0, "RightArm"))[2]),
            "path": float(rel[2] - line[2]),
            "head": float(loc(P(f, "Head") - P(0, "Head"))[2]),
        })
    # settle: the first frame after the peak where the lead foot is back and everything is still
    t_pk = rows[pk]["t"]
    end = len(rows) - 1
    for f in range(pk + 1, len(rows)):
        if abs(rows[f]["lead"]) < 0.6 and rows[f]["ext"] < 0.08 and abs(rows[f]["fwd"]) < 2.5:
            end = min(len(rows) - 1, f + 2)       # foot back, fist home (the shuffle after is not the punch)
            break
    # out to the target the fist only goes forward (the coil's shoulder turn pulls it back a touch,
    # which played as a twitch)
    run = 0.0
    for r in rows[:pk + 1]:
        run = max(run, r["ext"])
        r["ext"] = run
    # it ends in guard: ease every column to zero over the last third of the settle
    n_tail = max(1, (end - pk) // 3)
    for i, f in enumerate(range(end - n_tail + 1, end + 1)):
        k = (i + 1) / n_tail
        for key in rows[f]:
            if key not in ("t",):
                rows[f][key] *= (1.0 - k) ** 2
    t_end = rows[end]["t"]

    def warp(t):
        return PEAK_U * t / t_pk if t <= t_pk else PEAK_U + (1.0 - PEAK_U) * (t - t_pk) / (t_end - t_pk)
    us = np.linspace(0.0, 1.0, SAMPLES)
    keys = [k for k in rows[0] if k != "t"]
    tw = np.array([warp(r["t"]) for r in rows[:end + 1]])
    table = {k: [round(float(np.interp(u, tw, [r[k] for r in rows[:end + 1]])), 3) for u in us] for k in keys}
    table["u"] = [round(float(u), 3) for u in us]
    info = {"fps": fps, "peak_s": round(t_pk, 3), "settle_s": round(t_end, 3), "scale_in": round(float(s), 3)}
    return {"table": table, "info": info}


def write(res: dict, src: str) -> None:
    t = res["table"]
    lines = [f'"""Generated by tools/learn_punch.py from {src} - do not edit by hand.',
             "",
             "A straight punch from guard, time-normalised (u: 0 guard .. PEAK_U full extension .. 1 back in",
             "guard), measured along the punch line on a 72-inch figure. See tools/learn_punch.py for the columns.",
             f"Reference: {res['info']}",
             '"""',
             f"PEAK_U = {PEAK_U}",
             "STRAIGHT = {"]
    for k in ("u", "ext", "sh", "hip", "fwd", "dz", "lead", "rear", "elbow", "path", "head"):
        lines.append(f'    "{k}": {t[k]},')
    lines.append("}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv) -> None:
    src = Path(argv[0])
    blender = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    if "--blender" in argv:
        blender = argv[argv.index("--blender") + 1]
    js = sample_glb(src, blender) if src.suffix.lower() == ".glb" else src
    res = measure(js)
    write(res, src.name)
    print("wrote", OUT, res["info"])


if __name__ == "__main__":
    main(sys.argv[1:])
