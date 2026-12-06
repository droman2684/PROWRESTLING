"""Learn the stomp and the elbow strike from reference animations (a skinned GLB with the clips,
e.g. Meshy's "STOMP" and "Elbow_Strike") and write them as time-normalised profiles the live
renderer plays: src/render3d/strike_ref.py.

    .venv\\Scripts\\python tools\\learn_strike.py <reference.glb> [--stomp STOMP] [--elbow Elbow_Strike]
                                                [--blender <blender.exe>]

Each clip is sampled in Blender (tools/learn_kick.py's sampler), then measured relative to its first
frame (the guard) along the body's facing, in inches on a 72-inch figure:
    stomp   ank_x/y/z (stomping ankle from its guard spot), toe_x/y/z (foot direction), knee_x/y/z
            (knee from hip, the leg's pole), lean, sh (shoulder turn), hip (hip turn), dz (pelvis),
            lh_* / rh_* (hands from their guard spots)
            contact = the boot back down after the top of the lift
    elbow   el_x/y/z and ha_x/y/z (striking elbow and hand from their guard spots), oh_* (the other
            hand), lean, sh, hip, dz
            the reference throws a left then a right: the right one is used, from the left one's
            finish (the coil) - a short blend from guard into it is put in front
            contact = the striking elbow furthest across
Each is warped so contact lands at its PEAK (inside the game's hit window) and eased back to guard.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from learn_kick import sample_glb  # noqa: E402

OUT = ROOT / "src" / "render3d" / "strike_ref.py"
PEAK = {"stomp": 0.50, "elbow": 0.40}
SAMPLES = 25


def _frames(js: Path):
    d = json.loads(js.read_text(encoding="utf-8"))
    canon = {"neck": "Neck", "head_end": "HeadTop_End"}
    return [{canon.get(k, k): v for k, v in fr.items()} for fr in d["frames"]], float(d["fps"])


def _frame_of(F):
    P = lambda f, n: np.array(F[f][n][0], float)
    up = np.array((0.0, 0.0, 1.0))
    z0 = min(P(0, "LeftToeBase")[2], P(0, "RightToeBase")[2])
    s = 72.0 / (P(0, "HeadTop_End")[2] - z0)
    r0 = P(0, "RightUpLeg") - P(0, "LeftUpLeg")
    r0[2] = 0.0
    r0 /= np.linalg.norm(r0)
    fwd = np.cross(up, r0)
    if (P(0, "LeftToeBase") - P(0, "LeftFoot")) @ fwd < 0:
        fwd = -fwd
    right = np.cross(fwd, up)
    loc = lambda v: np.array((v @ right, v @ fwd, v @ up)) * s

    def yaw(a, b, f):
        v = P(f, b) - P(f, a)
        return math.degrees(math.atan2(float(v @ fwd), float(v @ right)))

    def pitch(f):
        v = P(f, "Neck") - P(f, "Hips")
        return math.degrees(math.atan2(float(v @ fwd), float(v @ up)))
    return P, loc, yaw, pitch


def _table(rows, t_contact, peak):
    t_end = rows[-1]["t"]
    n_tail = max(1, len(rows) // 4)
    for i, r in enumerate(rows[-n_tail:]):
        e = (i + 1) / n_tail
        e = e * e * (3.0 - 2.0 * e)
        for k in r:
            if k != "t":
                r[k] *= (1.0 - e)

    def warp(t):
        return peak * t / t_contact if t <= t_contact else peak + (1.0 - peak) * (t - t_contact) / (t_end - t_contact)
    tw = np.array([warp(r["t"]) for r in rows])
    us = np.linspace(0.0, 1.0, SAMPLES)
    keys = [k for k in rows[0] if k != "t"]
    out = {k: [round(float(np.interp(u, tw, [r[k] for r in rows])), 3) for u in us] for k in keys}
    out["u"] = [round(float(u), 3) for u in us]
    return out


def stomp(js: Path) -> dict:
    F, fps = _frames(js)
    P, loc, yaw, pitch = _frame_of(F)
    n = len(F)
    lift = {sd: max(P(f, sd + "Foot")[2] for f in range(n)) - P(0, sd + "Foot")[2] for sd in ("Left", "Right")}
    sd = max(lift, key=lift.get)
    a0 = P(0, sd + "Foot")
    top = max(range(n), key=lambda f: P(f, sd + "Foot")[2])
    contact = next((f for f in range(top, n) if loc(P(f, sd + "Foot") - a0)[2] < 1.0), n - 1)
    start = next((max(0, f - 2) for f in range(n) if np.linalg.norm(loc(P(f, sd + "Foot") - a0)) > 0.8
                  or abs(yaw("LeftArm", "RightArm", f) - yaw("LeftArm", "RightArm", 0)) > 6.0), 0)
    end = min(n - 1, contact + int(round(0.45 * fps)))
    rows = []
    for f in range(start, end + 1):
        ank = loc(P(f, sd + "Foot") - a0)
        toe = loc(P(f, sd + "ToeBase") - P(f, sd + "Foot"))
        toe /= max(1e-6, float(np.linalg.norm(toe)))
        toe0 = loc(P(0, sd + "ToeBase") - P(0, sd + "Foot"))
        toe0 /= max(1e-6, float(np.linalg.norm(toe0)))
        knee = loc(P(f, sd + "Leg") - P(f, sd + "UpLeg"))
        knee0 = loc(P(0, sd + "Leg") - P(0, sd + "UpLeg"))
        r = {"t": (f - start) / fps, "ank_x": ank[0], "ank_y": ank[1], "ank_z": ank[2],
             "toe_x": (toe - toe0)[0], "toe_y": (toe - toe0)[1], "toe_z": (toe - toe0)[2],
             "knee_x": (knee - knee0)[0], "knee_y": (knee - knee0)[1], "knee_z": (knee - knee0)[2],
             "lean": pitch(f) - pitch(0), "sh": yaw("LeftArm", "RightArm", f) - yaw("LeftArm", "RightArm", 0),
             "hip": yaw("LeftUpLeg", "RightUpLeg", f) - yaw("LeftUpLeg", "RightUpLeg", 0),
             "dz": loc(P(f, "Hips") - P(0, "Hips"))[2]}
        for side, key in (("Left", "lh"), ("Right", "rh")):
            h = loc((P(f, side + "Hand") - P(f, side + "Arm")) - (P(0, side + "Hand") - P(0, side + "Arm")))
            r[key + "_x"], r[key + "_y"], r[key + "_z"] = h
        rows.append(r)
    info = {"leg": sd, "start_s": round(start / fps, 3), "top_s": round(top / fps, 3),
            "contact_s": round(contact / fps, 3), "end_s": round(end / fps, 3)}
    return {"table": _table(rows, (contact - start) / fps, PEAK["stomp"]), "info": info}


def elbow(js: Path) -> dict:
    F, fps = _frames(js)
    P, loc, yaw, pitch = _frame_of(F)
    n = len(F)
    sh = [yaw("LeftArm", "RightArm", f) for f in range(n)]
    # the right elbow: the coil is the most negative shoulder turn before the biggest positive one
    hit = max(range(n), key=lambda f: sh[f])
    coil = min(range(hit), key=lambda f: sh[f])
    contact = min(range(coil, hit + 1), key=lambda f: loc(P(f, "RightForeArm") - P(f, "RightArm"))[0])
    back = next((f for f in range(hit, n) if abs(sh[f] - sh[0]) < 6.0), n - 1)
    end = min(n - 1, back + int(round(0.15 * fps)))
    lead_in = 0.22                               # seconds from guard into the coil
    rows = []

    def row(f, t):
        r = {"t": t}
        for nm, key in (("RightForeArm", "el"), ("RightHand", "ha"), ("LeftHand", "oh")):
            arm = "LeftArm" if key == "oh" else "RightArm"
            v = loc((P(f, nm) - P(f, arm)) - (P(0, nm) - P(0, arm)))
            r[key + "_x"], r[key + "_y"], r[key + "_z"] = v
        r.update({"lean": pitch(f) - pitch(0), "sh": sh[f] - sh[0],
                  "hip": yaw("LeftUpLeg", "RightUpLeg", f) - yaw("LeftUpLeg", "RightUpLeg", 0),
                  "dz": loc(P(f, "Hips") - P(0, "Hips"))[2]})
        return r
    first = row(coil, lead_in)
    rows.append({k: (0.0 if k != "t" else 0.0) for k in first})
    for f in range(coil, end + 1):
        rows.append(row(f, lead_in + (f - coil) / fps))
    info = {"coil_s": round(coil / fps, 3), "contact_s": round(contact / fps, 3), "end_s": round(end / fps, 3)}
    return {"table": _table(rows, lead_in + (contact - coil) / fps, PEAK["elbow"]), "info": info}


def write(res: dict, src: str) -> None:
    lines = [f'"""Generated by tools/learn_strike.py from {src} - do not edit by hand.',
             "",
             "Time-normalised stomp and elbow strike (u: 0 guard .. PEAK contact .. 1 back in guard), relative to",
             "the guard, inches on a 72-inch figure (x right, y forward, z up). See tools/learn_strike.py.",
             f"Reference: { {k: v['info'] for k, v in res.items()} }",
             '"""',
             f"PEAK = {PEAK}"]
    for name, r in res.items():
        t = r["table"]
        lines.append(f"{name.upper()} = {{")
        for k in ["u"] + [k for k in t if k != "u"]:
            lines.append(f'    "{k}": {t[k]},')
        lines.append("}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv) -> None:
    src = Path(argv[0])
    blender = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    if "--blender" in argv:
        blender = argv[argv.index("--blender") + 1]
    acts = {"stomp": argv[argv.index("--stomp") + 1] if "--stomp" in argv else "STOMP",
            "elbow": argv[argv.index("--elbow") + 1] if "--elbow" in argv else "Elbow_Strike"}
    res = {}
    for kind, act in acts.items():
        js = sample_glb(src, act, blender) if src.suffix.lower() == ".glb" else Path(str(src).replace("{act}", act))
        res[kind] = (stomp if kind == "stomp" else elbow)(js)
    write(res, src.name)
    print("wrote", OUT, {k: v["info"] for k, v in res.items()})


if __name__ == "__main__":
    main(sys.argv[1:])
